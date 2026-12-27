"""Exercise the native launcher, SQLite concurrency, a rental and persistence."""
import concurrent.futures
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import uuid

ROOT = Path(__file__).resolve().parent.parent
BASE = "http://127.0.0.1:5173/api/"


def call(path, data=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Token " + token
    if path == "action/":
        headers["Idempotency-Key"] = str(uuid.uuid4())
    request = Request(BASE + path, data=None if data is None else json.dumps(data).encode(), headers=headers)
    try:
        with urlopen(request, timeout=15) as response:
            return response.status, json.load(response)
    except HTTPError as error:
        return error.code, json.load(error)


def command(token, kind, **data):
    code, response = call("action/", {"kind": kind, "data": data}, token)
    assert code == 200, (kind, code, response)
    return response


def start(directory, output):
    options = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
    process = subprocess.Popen([sys.executable, "scripts/run_local.py", "--no-browser", "--data-dir", str(directory)],
                               cwd=ROOT, stdout=output, stderr=subprocess.STDOUT, **options)
    try:
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise AssertionError("Native launcher stopped; inspect native-smoke.log")
            try:
                code, state = call("health/")
                if code == 200:
                    return process
            except (URLError, OSError):
                pass
            time.sleep(0.5)
        raise AssertionError("Native launcher did not become ready")
    except BaseException:
        stop(process)
        raise


def stop(process):
    if process.poll() is None:
        process.send_signal(signal.CTRL_BREAK_EVENT if os.name == "nt" else signal.SIGINT)
        try:
            process.wait(timeout=20)
        except subprocess.TimeoutExpired:
            if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], check=False)
            else:
                process.kill()
            process.wait()


def main():
    with tempfile.TemporaryDirectory(prefix="polka-native-") as temporary:
        directory = Path(temporary)
        log = ROOT / "native-smoke.log"
        with log.open("w", encoding="utf-8") as output:
            process = start(directory, output)
            try:
                config = json.loads((directory / "settings.json").read_text())
                password = config["demo_password"]
                tokens = {}
                for user in ("renter", "renter2", "admin"):
                    code, result = call("login/", {"username": user, "password": password})
                    assert code == 200, result
                    tokens[user] = result["token"]
                _, state = call("state/", token=tokens["renter"])
                camera = next(item for item in state["items"] if item["category"] == "camera")
                def book(user):
                    return user, call("action/", {"kind": "book", "data": {"item": camera["id"], "rules_accepted": True}}, tokens[user])
                with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
                    results = list(executor.map(book, ("renter", "renter2")))
                assert sorted(result[1][0] for result in results) == [200, 400], results
                user, (_, response) = next(result for result in results if result[1][0] == 200)
                token = tokens[user]
                rental = response["rental"]
                for kind in ("arrive", "open", "take", "close_door"):
                    command(token, kind, rental=rental)
                command(token, "accept", rental=rental, charge_answer="yes")
                command(token, "arrive", rental=rental)
                command(token, "open", rental=rental)
                command(token, "return", rental=rental, observed_tag=camera["tag"], components=camera["components"],
                        placed=True, closed=True, connected=True, charge_level=10)
                _, state = call("state/", token=token)
                order = next(row for row in state["rentals"] if row["id"] == rental)
                assert order["state"] == "returned" and order["returned_at"]
                print("SQLite: concurrent booking, rental and return passed")
            finally:
                stop(process)
            # A restart must preserve the same users, token, receipt and photos folder.
            process = start(directory, output)
            try:
                _, state = call("state/", token=token)
                assert next(row for row in state["rentals"] if row["id"] == rental)["state"] == "returned"
                assert json.loads((directory / "settings.json").read_text()) == config
                assert (directory / "db.sqlite3").exists()
                command(tokens["admin"], "advance", seconds=1800)
                _, state = call("state/", token=token)
                assert next(i for i in state["items"] if i["id"] == camera["id"])["status"] == "available"
                print("SQLite: restart, persisted credentials and charging deadline passed")
            finally:
                stop(process)
    print("Native launcher smoke test passed")


if __name__ == "__main__":
    main()
