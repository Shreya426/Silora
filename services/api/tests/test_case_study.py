import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4

from build_case_study import build

from app.repositories.workspaces import WorkspaceRepository
from app.services.sahya import edition


def test_published_case_study_matches_settlement_engine():
    published = Path(__file__).resolve().parents[3] / "apps/web/src/features/study/book.json"
    book = build()
    assert json.loads(published.read_text(encoding="utf8")) == book
    assert book["totals"] == {
        "gross": "1690000",
        "paid": "1250000",
        "returned": "65000",
        "adjustments": "-15000",
        "remaining": "490000",
    }
    assert book["cases"][0]["remaining"] == "180000"
    assert book["cases"][1]["remaining"] == "65000"
    ids = {row["id"] for row in book["rows"]}
    assert len(ids) == len(book["rows"])
    assert all(set(edge["records"]) <= ids for edge in book["edges"])
    candidate = next(n for n in book["nodes"] if n["id"] == "CAN-241-4")
    assert candidate["degree"] == 0

    assert book["summary"] == {"disputed": "245000", "settled": 2, "pending": 1}
    assert set(book["sources"]) == ids
    assert len(book["reviews"]) == len(book["cases"]) == 6
    for case in book["cases"]:
        entries = [row for row in book["rows"] if row["invoice"] == case["id"]]
        assert book["reviews"][case["id"]]["citations"] == [r["id"] for r in entries]
        confirmed = [r for r in entries if r["status"] == "Confirmed"]
        assert int(case["paid"]) == sum(r["amount"] for r in confirmed if r["kind"] == "payment")
        assert int(case["remaining"]) == case["gross"] - int(case["paid"]) + int(
            case["returned"]
        ) + int(case["adjustments"])
    nodes = {node["id"] for node in book["nodes"]}
    assert all({edge["source"], edge["target"]} <= nodes for edge in book["edges"])


def test_concurrent_logins_share_one_stable_edition():
    edition.cache_clear()
    with ThreadPoolExecutor(max_workers=8) as workers:
        copies = list(workers.map(lambda _: edition(), range(32)))
    assert len(set(copies)) == 1
    assert edition.cache_info().currsize == 1
    assert json.loads(copies[0]) == build()


def test_workspace_presence_uses_only_active_memberships():
    db = Mock()
    db.user_id = uuid4()
    db.rows.return_value = [
        {"role": "owner", "workspaces": {"id": str(uuid4()), "cases": []}},
        {"role": "reviewer", "workspaces": {"id": str(uuid4()), "cases": [{"id": str(uuid4())}]}},
    ]
    result = WorkspaceRepository(db).available()
    assert [row["has_cases"] for row in result] == [False, True]
    table, query = db.rows.call_args.args
    assert table == "workspace_memberships"
    assert query["user_id"] == f"eq.{db.user_id}"
    assert query["active"] == "eq.true"
    assert query["workspaces.cases.limit"] == "1"
