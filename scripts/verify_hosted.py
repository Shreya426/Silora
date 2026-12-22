import argparse
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import time
import traceback
import uuid
from pathlib import Path

import httpx

parser = argparse.ArgumentParser(
    description="Run a hosted journey on a disposable development project."
)
parser.add_argument("--project-ref", required=True)
parser.add_argument("--confirm-test-fixtures", action="store_true", required=True)
project = parser.parse_args().project_ref
if not re.fullmatch("[a-z]{20}", project):
    parser.error("Invalid project reference")
root = Path(__file__).resolve().parents[1]
temporary = tempfile.TemporaryDirectory()
os.chdir(temporary.name)
cli = str(root / "node_modules/.bin/supabase.cmd")
sys.path.insert(0, str(root / "services/api"))
from app.config import Settings

Settings.model_config["env_file"] = None
from app.main import create_app

url = f"https://{project}.supabase.co"
keys = json.loads(
    subprocess.run(
        [
            cli,
            "projects",
            "api-keys",
            "--project-ref",
            project,
            "--reveal",
            "--output",
            "json",
        ],
        capture_output=True,
        check=True,
        timeout=60,
    ).stdout
)
pub, secret = [
    next(k["api_key"] for k in keys if k["type"] == kind)
    for kind in ("publishable", "secret")
]
if not (
    re.fullmatch(r"sb_publishable_[a-zA-Z0-9_-]{24,}", pub)
    and re.fullmatch(r"sb_secret_[a-zA-Z0-9_-]{24,}", secret)
):
    raise RuntimeError("No usable CLI keys")
api = create_app(
    Settings(
        supabase_url=url,
        supabase_publishable_key=pub,
        supabase_secret_key=secret,
        frontend_origin="http://127.0.0.1:3387",
    )
)
http = httpx.Client(base_url=url, timeout=18, trust_env=False)
tag = "siloraqa" + uuid.uuid4().hex[:14]
print("Test tag", tag)
pw = "S!2a" + secrets.token_urlsafe(24)
users = []
tokens = []
failed = []


def check(label, condition):
    print("PASS" if condition else "FAIL", label)
    if not condition:
        failed.append(label)


def req(who, method, path, body=None, headers=None, raw=None):
    h = {"apikey": secret if who == "admin" else pub}
    if isinstance(who, int):
        h["Authorization"] = "Bearer " + tokens[who]
    if headers:
        h.update(headers)
    return http.request(method, path, headers=h, json=body, content=raw)


def expect(r, label):
    if not r.is_success:
        try:
            code = str(r.json().get("error_code") or r.json().get("code") or "")
        except (ValueError, AttributeError):
            code = ""
        print(
            "ERROR",
            label,
            r.status_code,
            code if re.fullmatch("[A-Za-z_0-9]{1,40}", code) else "",
        )
        raise RuntimeError(label)
    return r.json() if r.content else None


def sql(query):
    f = Path(tag + ".sql")
    f.write_text(query, encoding="utf8")
    try:
        p = subprocess.run(
            [
                str(root / "node_modules/.bin/supabase.cmd"),
                "db",
                "query",
                "--remote=" + project,
                "--yes",
                "--file",
                str(f),
            ],
            check=False,
            capture_output=True,
            timeout=60,
        )
        if p.returncode:
            raise RuntimeError("CLI SQL")
    finally:
        f.unlink(missing_ok=True)


def rest(who, method, path, data=None):
    return req(
        who, method, "/rest/v1/" + path, data, {"Prefer": "return=representation"}
    )


def get(who, path):
    return expect(rest(who, "GET", path), "read " + path.split("?")[0])


def uid(value):
    return str(uuid.UUID(value))


def create_test_account(i):
    email = f"{tag}-{i}@example.invalid"
    data = {"email": email, "password": pw}
    if i == 0:
        created = expect(
            req(
                "admin",
                "POST",
                "/auth/v1/admin/generate_link",
                dict(data, type="signup"),
            ),
            "signup link",
        )
        users.append(uid(created["id"]))
        verified = expect(
            req(
                None,
                "POST",
                "/auth/v1/verify",
                {"token_hash": created["hashed_token"], "type": "signup"},
            ),
            "verify signup",
        )
        check("signup token confirmation", verified["user"]["id"] == users[0])
    else:
        created = expect(
            req(
                "admin", "POST", "/auth/v1/admin/users", dict(data, email_confirm=True)
            ),
            "fixture account",
        )
        users.append(uid(created["id"]))
    session = expect(
        req(None, "POST", "/auth/v1/token?grant_type=password", data), "password login"
    )
    if i == 0:
        session = expect(
            req(
                None,
                "POST",
                "/auth/v1/token?grant_type=refresh_token",
                {"refresh_token": session["refresh_token"]},
            ),
            "refresh",
        )
        check("refresh preserves identity", session["user"]["id"] == users[0])
    tokens.append(session["access_token"])


def storage_list(i, bucket, prefix):
    r = req(
        i,
        "POST",
        "/storage/v1/object/list/" + bucket,
        {"prefix": prefix + "/", "limit": 10, "offset": 0},
    )
    return expect(r, "list")


def remove(i, bucket, key):
    return req(i, "DELETE", "/storage/v1/object/" + bucket, {"prefixes": [key]})


import threading

import uvicorn

server = uvicorn.Server(
    uvicorn.Config(
        api, host="127.0.0.1", port=8387, log_level="critical", access_log=False
    )
)
thread = threading.Thread(target=server.run, daemon=True)
try:
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.1)
    if not server.started:
        raise RuntimeError("API unavailable")
    create_test_account(0)
    result = subprocess.run(
        ["node", "scripts/hosted-journeys.mjs"],
        cwd=root / "apps/web",
        check=False,
        capture_output=True,
        timeout=420,
        input=json.dumps(
            {
                "key": pub,
                "url": url,
                "email": tag + "-0@example.invalid",
                "password": pw,
                "tag": tag,
            }
        ),
        text=True,
    )
    for line in result.stdout.splitlines():
        if re.fullmatch("(PASS|FAIL) [a-zA-Z ]+", line):
            print(line)
    check("browser suite", result.returncode == 0)
except (
    RuntimeError,
    httpx.HTTPError,
    subprocess.SubprocessError,
    ValueError,
    KeyError,
    OSError,
) as e:
    failed.append("runner")
    print("Stopped", type(e).__name__, traceback.extract_tb(e.__traceback__)[-1].lineno)
finally:
    server.should_exit = True
    if users:
        # The client can log out without invalidating this independent QA session.
        for ws in get(0, "workspaces?select=id,name,created_by"):
            if ws["name"] not in [tag + "0", tag + "1"] or ws["created_by"] != users[0]:
                continue
            w = uid(ws["id"])
            for record in get(0, "cases?select=id&workspace_id=eq." + w):
                prefix = w + "/" + uid(record["id"])
                for row in storage_list("admin", "silora-documents", prefix):
                    if re.fullmatch("[0-9a-f]{32}", row["name"]):
                        check(
                            "object cleanup",
                            remove(
                                "admin", "silora-documents", prefix + "/" + row["name"]
                            ).is_success,
                        )
            sql(
                f"delete from public.workspaces where id='{w}' and created_by='{users[0]}' and name in ('{tag}0','{tag}1');"
            )
        check(
            "test account cleanup",
            req("admin", "DELETE", "/auth/v1/admin/users/" + users[0]).is_success,
        )
print("Failures", failed)
http.close()
os.chdir(root)
temporary.cleanup()
sys.exit(int(bool(failed)))
