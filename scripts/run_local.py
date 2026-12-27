"""Install and run the single-computer prototype without Docker or PostgreSQL."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import time
from urllib.request import urlopen
import venv
import webbrowser

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"


def checked(command, *, cwd=ROOT, env=None, shell=False):
    subprocess.run(command, cwd=cwd, env=env, shell=shell, check=True)


def prerequisites():
    if not (3, 12) <= sys.version_info[:2] < (3, 15):
        raise RuntimeError("Нужен Python 3.12–3.14. Проверенная версия для проекта — Python 3.12.")
    node = shutil.which("node")
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if not node or not npm:
        raise RuntimeError("Установите Node.js 24, закройте окно и откройте start-local.cmd снова.")
    version = subprocess.check_output([node, "--version"], text=True).strip()
    number = tuple(int(p) for p in version.lstrip("v").split("."))
    if number < (22, 12, 0):
        raise RuntimeError("Нужен Node.js 22.12 или новее. Рекомендуется Node.js 24.")
    return npm, version


def local_config(data_dir):
    import secrets
    data_dir.mkdir(parents=True, exist_ok=True)
    path = data_dir / "settings.json"
    if not path.exists():
        content = {"secret": secrets.token_urlsafe(48), "demo_password": secrets.token_urlsafe(12)}
        with path.open("x", encoding="utf-8") as file:
            json.dump(content, file, indent=2)
        try:
            path.chmod(0o600)
        except OSError:
            pass
    content = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(content.get("secret"), str) or not isinstance(content.get("demo_password"), str):
        raise RuntimeError("В settings.json нет локальных параметров. Не удаляйте базу — проверьте этот файл.")
    return content


def fingerprint(paths):
    result = hashlib.sha256()
    for path in paths:
        result.update(path.read_bytes())
    result.update(sys.version.encode())
    return result.hexdigest()


def ensure_dependencies(npm, env):
    directory = ROOT / ".venv-local"
    python = directory / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.exists():
        print("Создаю отдельное окружение Python…", flush=True)
        venv.EnvBuilder(with_pip=True).create(directory)
    requirements = BACKEND / "requirements-local.txt"
    stamp = directory / ".polka-requirements"
    expected = fingerprint([requirements])
    if not stamp.exists() or stamp.read_text() != expected:
        print("Устанавливаю Python-зависимости. При первом запуске нужен интернет…", flush=True)
        checked([str(python), "-m", "pip", "install", "-r", str(requirements)], env=env)
        stamp.write_text(expected)
    node_stamp = FRONTEND / "node_modules/.polka-install"
    expected = fingerprint([FRONTEND / "package-lock.json", FRONTEND / "package.json"])
    if not node_stamp.exists() or node_stamp.read_text() != expected:
        print("Устанавливаю зависимости интерфейса…", flush=True)
        # Only fixed npm commands are passed to the Windows command interpreter.
        checked([npm, "ci", "--no-audit", "--no-fund"], cwd=FRONTEND, env=env, shell=os.name == "nt")
        node_stamp.write_text(expected)
    return python


def ports_available():
    for port in (8000, 5173):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as connection:
            if connection.connect_ex(("127.0.0.1", port)) == 0:
                raise RuntimeError(f"Порт {port} уже занят. Возможно, Полка уже запущена. Закройте прежнее окно запуска.")


def wait_ready(processes, timeout=40):
    deadline = time.monotonic() + timeout
    urls = ["http://127.0.0.1:8000/api/health/", "http://127.0.0.1:5173/"]
    while time.monotonic() < deadline:
        if any(process.poll() is not None for process in processes):
            raise RuntimeError("Один из процессов остановился. Причина указана выше в этом окне.")
        try:
            for url in urls:
                with urlopen(url, timeout=1) as response:
                    if response.status != 200:
                        raise OSError("Сервер ещё не готов")
            return
        except OSError:
            time.sleep(0.3)
    raise RuntimeError("Приложение не запустилось за 40 секунд. Проверьте сообщения выше.")


def stop(process):
    if process.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check Python and Node without installing anything")
    parser.add_argument("--prepare-only", action="store_true", help="Install dependencies and prepare the local database")
    parser.add_argument("--no-browser", action="store_true", help="Do not open the browser automatically")
    parser.add_argument("--data-dir", type=Path, default=ROOT / ".local-data")
    args = parser.parse_args()
    npm, node_version = prerequisites()
    print(f"Python {sys.version.split()[0]} · Node.js {node_version}", flush=True)
    if args.check:
        return
    if not args.prepare_only:
        ports_available()
    data_dir = args.data_dir.resolve()
    config = local_config(data_dir)
    env = os.environ.copy()
    env.update({
        "POLKA_DATABASE": "sqlite", "POLKA_SQLITE_TEST": "0",
        "POLKA_DATA_DIR": str(data_dir), "POLKA_DEMO_PASSWORD": config["demo_password"],
        "DJANGO_SECRET_KEY": config["secret"], "DJANGO_DEBUG": "1", "POLKA_SIMULATOR": "1",
        "DJANGO_ALLOWED_HOSTS": "localhost,127.0.0.1,testserver", "PYTHONUTF8": "1",
    })
    python = ensure_dependencies(npm, env)
    (BACKEND / "staticfiles").mkdir(exist_ok=True)
    for command in (["migrate", "--noinput"], ["seed_demo"]):
        checked([str(python), "manage.py", *command], cwd=BACKEND, env=env)
    # WAL and a busy timeout allow the UI and deadline worker to share the local file.
    import sqlite3
    with sqlite3.connect(data_dir / "db.sqlite3") as database:
        database.execute("PRAGMA journal_mode=WAL")
    print("\nАккаунты: renter, renter2, owner, admin", flush=True)
    print("Пароль для первого входа: " + config["demo_password"], flush=True)
    print("Параметры входа сохранены в " + str(data_dir / "settings.json"), flush=True)
    print("Существующие аккаунты и заказы не перезаписываются.", flush=True)
    if args.prepare_only:
        return
    commands = [
        ([str(python), "manage.py", "runserver", "127.0.0.1:8000", "--noreload"], BACKEND, False),
        ([str(python), "manage.py", "process_deadlines", "--loop"], BACKEND, False),
        ([npm, "run", "dev"], FRONTEND, os.name == "nt"),
    ]
    processes = []
    options = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
    try:
        for command, cwd, shell in commands:
            processes.append(subprocess.Popen(command, cwd=cwd, env=env, shell=shell, **options))
        wait_ready(processes)
        print("\nПолка готова: http://127.0.0.1:5173", flush=True)
        print("Оставьте это окно открытым. Для остановки нажмите Ctrl+C.", flush=True)
        if not args.no_browser:
            webbrowser.open("http://127.0.0.1:5173")
        while all(process.poll() is None for process in processes):
            time.sleep(0.5)
        raise RuntimeError("Один из процессов завершился. Приложение остановлено.")
    except KeyboardInterrupt:
        print("\nОстанавливаю Полку…", flush=True)
    finally:
        for process in reversed(processes):
            stop(process)


if __name__ == "__main__":
    if os.name == "nt":
        def interrupt(signum, frame):
            raise KeyboardInterrupt
        signal.signal(signal.SIGBREAK, interrupt)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except (RuntimeError, subprocess.CalledProcessError, OSError, ValueError) as error:
        print("\nНе удалось запустить Полку: " + str(error), file=sys.stderr)
        sys.exit(1)
