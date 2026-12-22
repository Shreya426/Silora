"""Disposable PostgreSQL + real API/worker with synthetic identity and loopback Storage."""

import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from uuid import UUID, uuid4

import httpx
import psycopg
from fastapi import Request
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.config import Settings

Settings.model_config["env_file"] = None
from fixtures.document_intelligence.generate import generate

from app.auth import Identity, Membership, current_user
from app.main import create_app
from app.repositories.postgrest import Postgrest, user_database

actor = UUID("10000000-0000-4000-8000-000000000001")
config = json.load(sys.stdin)
if config["host"] != "127.0.0.1":
    raise RuntimeError("Loopback required")
objects: dict[str, bytes] = {}


def connect():
    return psycopg.connect(
        host=config["host"],
        port=config["port"],
        dbname="postgres",
        user="postgres",
        password=config["password"],
        row_factory=dict_row,
    )


class Storage(BaseHTTPRequestHandler):
    def log_message(self, *args):
        return

    def do_POST(self):
        assert self.headers["apikey"] == "local-test"
        if self.path == "/rest/v1/rpc/record_application_error":
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            with connect() as db:
                db.execute("set local role service_role")
                db.execute("select public.record_application_error(%s)", (Jsonb(data["p_event"]),))
            self.send_response(204)
            self.end_headers()
            return
        if self.path == "/rest/v1/rpc/append_investigation":
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            with connect() as db:
                db.execute("set local role service_role")
                result = db.execute(
                    "select public.append_investigation(%s,%s,%s,%s,%s,%s,%s,%s) as n",
                    (
                        data["p_workspace"],
                        data["p_case"],
                        data["p_actor"],
                        data["p_version"],
                        data["p_digest"],
                        data["p_reviews"],
                        Jsonb(data["p_request"]),
                        Jsonb(data["p_answer"]),
                    ),
                ).fetchone()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(str(result["n"]).encode())
            return
        if self.path == "/rest/v1/rpc/save_intelligence":
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            with connect() as db:
                db.execute("set local role service_role")
                result = db.execute(
                    "select public.save_intelligence(%s,%s,%s,%s,%s,%s) as id",
                    (
                        data["p_workspace"],
                        data["p_case"],
                        data["p_actor"],
                        data["p_version"],
                        data["p_digest"],
                        Jsonb(data["p_analysis"]),
                    ),
                ).fetchone()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(str(result["id"])).encode())
            return
        if self.path == "/rest/v1/rpc/append_reconciliation":
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            with connect() as db:
                db.execute("set local role service_role")
                result = db.execute(
                    "select public.append_reconciliation(%s,%s,%s,%s,%s) as version",
                    (
                        data["p_workspace"],
                        data["p_case"],
                        data["p_actor"],
                        json.dumps(data["p_command"]),
                        json.dumps(data["p_result"]),
                    ),
                ).fetchone()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(str(result["version"]).encode())
            return
        objects[self.path] = self.rfile.read(int(self.headers["Content-Length"]))
        with connect() as db:
            db.execute(
                "insert into storage.objects(bucket_id,name) values('silora-documents',%s)",
                (self.path.split("silora-documents/")[1],),
            )
        self.send_response(200)
        self.end_headers()

    def do_GET(self):
        assert self.headers["apikey"] == "local-test"
        self.send_response(200)
        self.end_headers()
        self.wfile.write(objects[self.path])


def transport(request: httpx.Request) -> httpx.Response:
    body = json.loads(request.content or b"{}")
    params = request.url.params
    with connect() as db:
        db.execute("set local role authenticated")
        db.execute("select set_config('request.jwt.claim.sub',%s,true)", (str(actor),))
        if request.url.path == "/rpc/investigation_history":
            row = db.execute(
                "select public.investigation_history(%s,%s,%s) as data",
                (body["p_workspace"], body["p_case"], body["p_session"]),
            ).fetchone()
            return httpx.Response(200, json=row["data"])
        if request.url.path == "/rpc/intelligence_state":
            try:
                row = db.execute(
                    "select public.intelligence_state(%s,%s,%s,%s) as data",
                    (
                        body["p_workspace"],
                        body["p_case"],
                        body["p_run"],
                        Jsonb(body["p_review"]) if body["p_review"] else None,
                    ),
                ).fetchone()
                return httpx.Response(200, json=row["data"])
            except psycopg.Error as exc:
                if exc.sqlstate == "PT409":
                    return httpx.Response(409)
                raise
        if request.url.path == "/rpc/reconciliation_state":
            row = db.execute(
                "select public.reconciliation_state(%s,%s) as data",
                (body["p_workspace"], body["p_case"]),
            ).fetchone()
            return httpx.Response(200, json=row["data"])
        if request.url.path in {"/rpc/audit_evidence_access", "/rpc/read_governance"}:
            params_tuple = (body["p_workspace"], body["p_document"], body["p_extraction"])
            if "p_restricted" in body:
                value = db.execute(
                    "select public.read_governance(%s,%s,%s,%s) as value",
                    (*params_tuple, body["p_restricted"]),
                ).fetchone()
            else:
                value = db.execute(
                    "select public.audit_evidence_access(%s,%s,%s) as value", params_tuple
                ).fetchone()
            return httpx.Response(200, json=value["value"])
        if request.url.path == "/rpc/enqueue_document":
            job = db.execute(
                "select public.enqueue_document(%s,%s,%s,%s) as id",
                tuple(
                    body[key] for key in ("p_workspace", "p_document", "p_request", "p_pipeline")
                ),
            ).fetchone()
            return httpx.Response(200, json=str(job["id"]))
        if request.url.path == "/rpc/review_document_extraction":
            try:
                row = db.execute(
                    "select public.review_document_extraction(%s,%s,%s,%s,%s,%s,%s,%s) as revision",
                    (
                        body["p_workspace"],
                        body["p_document"],
                        body["p_extraction"],
                        body["p_expected"],
                        body["p_action"],
                        body["p_fact"],
                        Jsonb(body["p_value"]) if body["p_value"] is not None else None,
                        body["p_note"],
                    ),
                ).fetchone()
                return httpx.Response(200, json=row["revision"])
            except psycopg.Error as exc:
                if exc.sqlstate == "PT409":
                    return httpx.Response(409, json={})
                raise
        if request.url.path == "/rpc/document_summaries":
            rows = db.execute(
                "select * from public.document_summaries(%s,%s::uuid[])",
                (body["p_workspace"], body["p_documents"]),
            ).fetchall()
        elif request.url.path in {
            "/document_extractions",
            "/extracted_facts",
            "/document_classifications",
            "/document_extraction_reviews",
            "/review_history",
            "/extraction_processing_metadata",
            "/current_field_reviews",
            "/document_processing_attempts",
        }:
            columns = (
                sql.SQL(",").join(map(sql.Identifier, params["select"].split(",")))
                if "select" in params
                else sql.SQL("*")
            )
            conditions = []
            args = []
            for key, val in params.items():
                if val.startswith("eq."):
                    conditions.append(sql.SQL("{}=%s").format(sql.Identifier(key)))
                    args.append(val[3:])
                elif val.startswith("in.("):
                    conditions.append(sql.SQL("{}=any(%s::uuid[])").format(sql.Identifier(key)))
                    args.append(val[4:-1].split(","))
            rows = db.execute(
                sql.SQL("select {} from {} where {}").format(
                    columns, sql.Identifier(request.url.path[1:]), sql.SQL(" and ").join(conditions)
                )
                + (
                    sql.SQL(" order by version desc")
                    if params.get("order") == "version.desc"
                    else sql.SQL("")
                ),
                args,
            ).fetchall()
        elif request.url.path == "/cases":
            rows = db.execute(
                "select * from public.cases where workspace_id=%s and id=%s", (actor, actor)
            ).fetchall()
        elif request.method == "POST" and request.url.path == "/documents":
            rows = db.execute(
                """insert into public.documents(id,workspace_id,case_id,object_key,uploaded_by,original_name,media_type,size_bytes,sha256,document_type)
    values(%(id)s,%(workspace_id)s,%(case_id)s,%(object_key)s,%(uploaded_by)s,%(original_name)s,%(media_type)s,%(size_bytes)s,%(sha256)s,%(document_type)s) returning *""",
                body,
            ).fetchall()
        elif request.url.path == "/documents" and "sha256" in params:
            rows = db.execute(
                "select id from public.documents where workspace_id=%s and sha256=%s",
                (actor, params["sha256"][3:]),
            ).fetchall()
        elif request.url.path == "/documents" and "id" not in params:
            rows = db.execute(
                "select * from public.documents where workspace_id=%s and deleted_at is null order by created_at desc",
                (actor,),
            ).fetchall()
        elif request.url.path == "/documents":
            rows = db.execute(
                "select * from public.documents where workspace_id=%s and id=%s",
                (actor, params["id"][3:]),
            ).fetchall()
        elif request.url.path == "/document_processing_jobs":
            rows = db.execute(
                """select id,workspace_id,case_id,document_id,requested_by,request_key,pipeline_version,source_sha256,status,attempt_count,max_attempts,next_attempt_at,error_code,started_at,finished_at,created_at,updated_at from public.document_processing_jobs where workspace_id=%s and document_id=%s""",
                (actor, params["document_id"][3:]),
            ).fetchall()
        else:
            raise AssertionError(request.url.path)
        return httpx.Response(
            200,
            content=json.dumps(rows, default=str),
            headers={"content-range": f"0-0/{len(rows)}"},
        )


def verify(url: str) -> None:
    from psycopg import sql

    worker_password = uuid4().hex
    with connect() as db:
        db.execute(
            sql.SQL(
                "create role test_worker login noinherit password {} in role silora_document_worker"
            ).format(sql.Literal(worker_password))
        )
    broker_password = uuid4().hex
    with connect() as db:
        db.execute(
            sql.SQL(
                "create role test_broker login noinherit password {} in role silora_storage_broker"
            ).format(sql.Literal(broker_password))
        )
    settings = Settings.model_validate(
        {
            "supabase_url": url,
            "supabase_publishable_key": "sb_publishable_synthetic",
            "supabase_secret_key": "local-test",
            "worker_database_url": f"postgresql://test_worker:{worker_password}@127.0.0.1:{config['port']}/postgres",
            "worker_heartbeat_seconds": 1,
            "worker_lease_seconds": 8,
        }
    )
    app = create_app(settings)

    def synthetic_user(request: Request) -> Identity:
        request.state.actor = actor
        return Identity.model_validate({"user_id": actor, "token": "synthetic"})

    app.dependency_overrides[current_user] = synthetic_user
    app.state.auth.get_active_membership = lambda user, w: Membership(
        workspace_id=w, user_id=actor, role="owner", active=True
    )
    with (
        TestClient(app) as api,
        httpx.Client(
            transport=httpx.MockTransport(transport), base_url="http://localhost/"
        ) as client,
        tempfile.TemporaryDirectory() as folder,
    ):
        app.dependency_overrides[user_database] = lambda: Postgrest(client, actor)
        generate(Path(folder))
        base = f"/api/v1/workspaces/{actor}"
        if os.getenv("SILORA_LOCAL_PIPELINE") == "1":
            import uvicorn

            from app.workers.run_processing import build_worker

            worker = build_worker(settings)

            import pymupdf

            with pymupdf.open() as pdf:
                page = pdf.new_page()
                for i, line in enumerate(
                    [
                        "PAYMENT PROOF",
                        "UTR: TEST0001",
                        "Payment Date: 16-12-2026",
                        "Amount: 5000",
                        "Currency: INR",
                        "Invoice Reference: INV-001",
                    ]
                ):
                    page.insert_text((40, 62 + i * 35), line, fontname="cour", fontsize=14)
                pdf.save(Path(folder, "instalment.pdf"))
            for suffix in ("A", "B"):
                with pymupdf.open() as pdf:
                    page = pdf.new_page()
                    for index, line in enumerate(
                        [
                            "INVOICE",
                            "Seller: Synthetic " + suffix,
                            "Invoice Number: TEST-" + suffix,
                            "Invoice Date: 15-12-2026",
                            "Currency: USD",
                            "Total: 100",
                            "Seller Bank Account: 000000123456",
                            "Seller IFSC: TEST0000001",
                        ]
                    ):
                        page.insert_text((40, 62 + index * 35), line, fontname="cour", fontsize=14)
                    pdf.save(Path(folder, "supplier-" + suffix + ".pdf"))
            for filename in ("invoice.pdf", "instalment.pdf", "supplier-A.pdf", "supplier-B.pdf"):
                uploaded = api.post(
                    f"{base}/cases/{actor}/documents",
                    files={
                        "file": (filename, Path(folder, filename).read_bytes(), "application/pdf")
                    },
                )
                assert uploaded.status_code == 201
                resource = base + "/documents/" + uploaded.json()["id"]
                assert (
                    api.post(resource + "/process", json={"request_key": str(uuid4())}).status_code
                    == 202
                )
                assert worker.run_once()
                version = api.get(resource + "/extractions").json()[0]
                assert (
                    api.post(
                        resource + "/reviews",
                        json={
                            "action": "confirmed",
                            "extraction_id": version["id"],
                            "expected_revision": 0,
                        },
                    ).status_code
                    == 200
                )
            check = api.get(base + f"/cases/{actor}/reconciliation").json()
            assert any(pair["eligible"] for pair in check["result"]["candidates"]), [
                (r["kind"], r["issues"]) for r in check["result"]["records"]
            ]

            state = api.get(base + f"/cases/{actor}/intelligence")
            assert state.status_code == 200
            with connect() as db:
                bound = db.execute(
                    "select silora_private.analysis_bindings(%s,%s) as data", (actor, actor)
                ).fetchone()["data"]
                assert len([row for row in bound if row["account"]]) == 2

            def process():
                worker._lane()

            if os.getenv("SILORA_GRAPH_DEMO") == "1":
                from intelligence_demo import graph_fixture

                Path(folder, "graph.json").write_text(
                    graph_fixture().model_dump_json(), encoding="utf8"
                )
            lane = threading.Thread(target=process, daemon=True)
            with connect() as db:
                db.execute(
                    "update auth.users set email='reviewer@example.invalid', email_confirmed_at=now() where id=%s",
                    (actor,),
                )
            browser_app = create_app(settings)
            browser_app.dependency_overrides.update(app.dependency_overrides)
            browser_app.state.auth.get_active_membership = app.state.auth.get_active_membership
            server = uvicorn.Server(
                uvicorn.Config(browser_app, host="127.0.0.1", port=55440, access_log=False)
            )
            frontend = threading.Thread(target=server.run, daemon=True)
            frontend.start()
            lane.start()
            try:
                subprocess.run(
                    [
                        "node",
                        "node_modules/@playwright/test/cli.js",
                        "test",
                    ],
                    cwd=Path(__file__).resolve().parents[3] / "apps/web",
                    env={
                        **os.environ,
                        "SILORA_E2E": "1",
                        "PLAYWRIGHT_CHANNEL": "msedge",
                        "SILORA_INVOICE_FIXTURE": str(Path(folder, "mixed.pdf")),
                    },
                    timeout=480,
                    check=True,
                )
            finally:
                worker.shutdown.set()
                server.should_exit = True
                frontend.join(10)
                lane.join(10)
            with connect() as db:
                assert db.execute(
                    """select reference_id from silora_private.application_errors
                       where user_id=%s and user_email='reviewer@example.invalid'
                       and source='api' and http_status=422 and line_number>0
                       and function_name <> 'unknown' and error_statement like '%%' || function_name
                       and occurred_at is not null""",
                    (actor,),
                ).fetchone(), "Missing correlated allocation rejection"
            return
        if os.getenv("SILORA_ALL_CATEGORIES") == "1":
            from app.workers.run_processing import build_worker

            worker = build_worker(settings)
            cases = {
                "statement.pdf": "bank_statement",
                "receipt.pdf": "receipt",
                "order.pdf": "purchase_order",
                "delivery.pdf": "delivery_challan",
                "credit.pdf": "credit_note",
                "debit.pdf": "debit_note",
                "transfer.pdf": "payment_proof",
                "contract.pdf": "contract",
                "other.csv": "other",
                "invalid.pdf": "invoice",
            }
            Path(folder, "other.csv").write_text("Other document\nTitle: Synthetic\n")
            for name, category in cases.items():
                data = Path(folder, name).read_bytes()
                response = api.post(
                    f"{base}/cases/{actor}/documents",
                    files={
                        "file": (
                            name,
                            data,
                            "text/csv" if name.endswith(".csv") else "application/pdf",
                        )
                    },
                )
                assert response.status_code == 201, (name, response.status_code)
                prefix = base + "/documents/" + response.json()["id"]
                assert (
                    api.post(prefix + "/process", json={"request_key": str(uuid4())}).status_code
                    == 202
                )
                assert worker.run_once()
                status = api.get(prefix + "/processing-status").json()
                assert status["status"] == (
                    "partially_completed" if name == "invalid.pdf" else "completed"
                ), (name, status["error_code"])
                version = api.get(prefix + "/extractions").json()[0]
                resource = prefix + "/extractions/" + version["id"]
                detail = api.get(resource).json()
                assert detail["classification"]["category"] == category and detail["fields"]
                assert api.get(resource + "/privacy").json()["status"] == "ready"
                assert api.get(resource + "/standardization").json()["canonical"]
                action = "rejected" if name == "invalid.pdf" else "confirmed"
                assert (
                    api.post(
                        prefix + "/reviews",
                        json={
                            "action": action,
                            "expected_revision": 0,
                            "extraction_id": version["id"],
                        },
                    ).json()
                    == 1
                )
                assert api.get(resource).json()["history"][0]["action"] == action
                assert api.get(prefix + "/download").content == data
                print("PASS", category, action, flush=True)
            endpoint = f"{base}/cases/{actor}/reconciliation"
            review = api.get(endpoint).json()
            assert len(review["result"]["records"]) >= 10
            command = {
                "action": "start",
                "request_id": str(uuid4()),
                "version": review["version"],
                "digest": review["digest"],
            }
            saved = api.post(endpoint, json=command)
            assert saved.status_code == 200 and saved.json()["version"] == review["version"] + 1
            assert api.post(endpoint, json=command).json() == saved.json()
            print("PASS case projection and idempotent API publication")
            return
        for name in ("invoice.pdf", "scan.pdf"):
            started = time.perf_counter()
            content = Path(folder, name).read_bytes()
            response = api.post(
                f"{base}/cases/{actor}/documents",
                files={"file": (name, content, "application/pdf")},
            )
            assert response.status_code == 201, response.status_code
            uploaded = time.perf_counter()
            doc = response.json()["id"]
            prefix = f"{base}/documents/{doc}"
            body = {"request_key": str(uuid4())}
            queued = api.post(prefix + "/process", json=body)
            assert queued.status_code == 202, queued.status_code
            assert api.post(prefix + "/process", json=body).json() == queued.json()
            assert api.get(prefix + "/processing-status").json()["status"] == "pending"
            if name == "invoice.pdf" and os.getenv("SILORA_RECOVERY") == "1":
                from app.repositories.document_intelligence.worker_repository import (
                    BrokerRepository,
                )

                # Abrupt exit after a real claim commits. No heartbeat or finally block runs.
                crashed = subprocess.run(
                    [
                        sys.executable,
                        "-c",
                        "import sys,os,uuid;from app.config import Settings;Settings.model_config['env_file']=None;from app.repositories.document_intelligence.worker_repository import WorkerRepository;job=WorkerRepository(Settings(worker_database_url=sys.stdin.read(),worker_lease_seconds=6,worker_heartbeat_seconds=1)).claim(uuid.uuid4());assert job;os._exit(37)",
                    ],
                    cwd=Path(__file__).resolve().parents[1],
                    input=settings.worker_database_url.get_secret_value(),
                    text=True,
                    timeout=30,
                    check=False,
                )
                assert crashed.returncode == 37
                with connect() as db:
                    claim = db.execute(
                        "select id,lease_owner,attempt_count from public.document_processing_jobs where id=%s and status='processing'",
                        (queued.json()["job_id"],),
                    ).fetchone()
                broker = BrokerRepository(
                    Settings(
                        worker_database_url=f"postgresql://test_broker:{broker_password}@127.0.0.1:{config['port']}/postgres"
                    )
                )
                ticket = claim["id"], claim["lease_owner"], claim["attempt_count"]
                assert broker.bound_input(*ticket).id == UUID(doc)
                with psycopg.connect(broker.dsn.get_secret_value()) as check:
                    try:
                        check.execute("set local role silora_document_worker")
                    except psycopg.errors.InsufficientPrivilege:
                        check.rollback()
                    else:
                        raise AssertionError("Broker can assume the worker role")
                time.sleep(6.1)
                assert broker.bound_input(*ticket) is None
            run = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    "import sys,json;from app.config import Settings;Settings.model_config['env_file']=None;from app.workers.run_processing import build_worker;assert build_worker(Settings.model_validate(json.load(sys.stdin))).run_once();import ctypes;counts=(ctypes.c_size_t*10)();assert ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1),ctypes.byref(counts),ctypes.sizeof(counts));print('worker_peak_working_set_bytes',counts[1])",
                ],
                cwd=Path(__file__).resolve().parents[1],
                text=True,
                timeout=160,
                check=False,
                input=json.dumps(
                    {
                        "supabase_url": url,
                        "supabase_publishable_key": "sb_publishable_synthetic",
                        "supabase_secret_key": "local-test",
                        "worker_database_url": settings.worker_database_url.get_secret_value(),
                        "worker_heartbeat_seconds": 1,
                        "worker_lease_seconds": 8,
                    }
                ),
            )
            assert run.returncode == 0
            if name == "invoice.pdf" and os.getenv("SILORA_RECOVERY") == "1":
                with connect() as db:
                    outcomes = db.execute(
                        "select outcome from public.document_processing_attempts where job_id=%s order by attempt_number",
                        (queued.json()["job_id"],),
                    ).fetchall()
                    assert [r["outcome"] for r in outcomes] == ["expired", "completed"], outcomes
                print("PASS abrupt worker exit, broker isolation, expiry and restart")
            job = api.get(prefix + "/processing-status").json()
            assert job["status"] == "completed", (job["status"], job["error_code"])
            assert api.get(prefix + "/download").content == content
            print(
                name,
                "upload_ms",
                round((uploaded - started) * 1000),
                "through_worker_ms",
                round((time.perf_counter() - started) * 1000),
                flush=True,
            )
            summary = api.post(base + "/document-summaries", json={"documents": [doc]}).json()[0]
            assert summary["category"] == "invoice"
            version = api.get(prefix + "/extractions").json()[0]
            resource = prefix + "/extractions/" + version["id"]
            preview = api.get(resource + "/privacy").json()
            assert (
                preview["status"] == "ready"
                and "ABC Traders" not in json.dumps(preview)
                and preview["pages"]
            )
            standard = api.get(resource + "/standardization").json()
            assert standard["canonical"] and "pages" not in standard
            detail = api.get(resource).json()
            fact = next(f for f in detail["fields"] if f["fact_type"] == "invoice.total")
            assert fact["source_locator"]["engine_version"]
            correction = {
                "expected_revision": 0,
                "extraction_id": version["id"],
                "fact_id": fact["id"],
                "action": "corrected",
                "new_value": "123.45",
            }
            assert (
                api.post(
                    prefix + "/reviews", json={**correction, "new_value": "12.345"}
                ).status_code
                == 422
            )
            assert api.post(prefix + "/reviews", json=correction).json() == 1
            assert api.post(prefix + "/reviews", json=correction).status_code == 409
            assert (
                api.post(
                    prefix + "/reviews",
                    json={
                        "expected_revision": 1,
                        "extraction_id": version["id"],
                        "action": "confirmed",
                    },
                ).json()
                == 2
            )
            reviewed = api.get(resource).json()
            assert reviewed["corrections"][fact["id"]] == "123.45" and len(reviewed["history"]) == 2
            assert reviewed["fields"] == detail["fields"]
            assert api.get(prefix + "/download").content == content
            with connect() as db:
                print(
                    "queue_ms",
                    db.execute(
                        "select extract(epoch from started_at-created_at)*1000 as ms from public.document_processing_jobs where id=%s",
                        (version["job_id"],),
                    ).fetchone()["ms"],
                )
                rows = db.execute(
                    """select f.fact_type,f.normalized_value,f.source_locator,m.page_count,m.page_methods,c.category,e.version
    from public.document_extractions e join public.extracted_facts f on f.extraction_id=e.id
    join public.extraction_processing_metadata m on m.extraction_id=e.id join public.document_classifications c on c.extraction_id=e.id
    where e.document_id=%s and e.job_id=%s and e.workspace_id=%s""",
                    (doc, queued.json()["job_id"], actor),
                ).fetchall()
                assert rows and all(r["version"] == 1 and r["category"] == "invoice" for r in rows)
                fields = {r["fact_type"]: r["normalized_value"] for r in rows}
                if name == "invoice.pdf":
                    assert [
                        fields["invoice." + k]
                        for k in ("invoice_number", "invoice_date", "seller", "total")
                    ] == ["INV-001", "2026-12-15", "ABC Traders", "11800"]
                    assert (
                        rows[0]["page_count"] == 2
                        and next(r for r in rows if r["fact_type"] == "invoice.total")[
                            "source_locator"
                        ]["page"]
                        == 2
                    )
                else:
                    assert fields["invoice.invoice_number"] == "INV-802" and rows[0][
                        "page_methods"
                    ] == ["tesseract"]
                print(
                    "PASS",
                    name,
                    "upload, enqueue, separate worker, persisted",
                    len(rows),
                    "fields, original unchanged",
                    flush=True,
                )


with ThreadingHTTPServer(("127.0.0.1", 0), Storage) as server:
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        verify(f"http://127.0.0.1:{server.server_port}")
    finally:
        server.shutdown()
        thread.join()
