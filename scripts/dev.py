"""Optional native development. PostgreSQL, Python and Node must already be installed."""
import os
import subprocess
import sys
from pathlib import Path

root=Path(__file__).resolve().parent.parent
if (root/".env").exists():
    for line in (root/".env").read_text().splitlines():
        if "=" in line and not line.startswith("#"):
            k,v=line.split("=",1);os.environ.setdefault(k,v)
os.environ.setdefault("DATABASE_URL","postgresql://polka:polka@127.0.0.1:5432/polka")
python=sys.executable
for command in (["migrate","--noinput"],["seed_demo"]):
    subprocess.run([python,"manage.py",*command],cwd=root/"backend",check=True)
processes=[]
try:
    processes.append(subprocess.Popen([python,"manage.py","runserver","127.0.0.1:8000","--noreload"],cwd=root/"backend"))
    processes.append(subprocess.Popen([python,"manage.py","process_deadlines","--loop"],cwd=root/"backend"))
    subprocess.run(["npm.cmd" if os.name=="nt" else "npm","run","dev"],cwd=root/"frontend",check=True)
except KeyboardInterrupt:pass
finally:
    for proc in processes:proc.terminate()
    for proc in processes:proc.wait()
