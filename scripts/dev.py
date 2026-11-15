"""Start API, Celery worker, and Next.js together without Docker or honcho."""

from __future__ import annotations

import os
import shutil
import signal
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / "apps" / "api" / "venv" / "Scripts" / "python.exe"
if not PYTHON.exists():
    PYTHON = ROOT / "apps" / "api" / "venv" / "bin" / "python"

COMMANDS = [
    ([str(PYTHON), "-m", "uvicorn", "app.main:app", "--reload", "--host", "0.0.0.0", "--port", "8000"], ROOT / "apps" / "api"),
    ([str(PYTHON), "-m", "celery", "-A", "app.workers.celery_app.celery_app", "worker", "--loglevel=info"], ROOT / "apps" / "api"),
    (["npm", "--prefix", "apps/web", "run", "dev"], ROOT),
]
if shutil.which("npm") is None:
    npm_cmd = ROOT / "node_modules" / ".bin" / "next.cmd"
    COMMANDS[2] = (["cmd.exe", "/c", str(npm_cmd), "dev", "-p", "3000"], ROOT / "apps" / "web")
processes: list[subprocess.Popen[bytes]] = []


def stop_processes(*_: object) -> None:
    for process in processes:
        if process.poll() is None:
            process.terminate()
    for process in processes:
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
    raise SystemExit(0)


signal.signal(signal.SIGINT, stop_processes)
signal.signal(signal.SIGTERM, stop_processes)
environment = os.environ.copy()
existing_pythonpath = environment.get("PYTHONPATH")
environment["PYTHONPATH"] = str(ROOT / "apps" / "api") + (os.pathsep + existing_pythonpath if existing_pythonpath else "")
for command, working_directory in COMMANDS:
    processes.append(subprocess.Popen(command, cwd=working_directory, env=environment))
try:
    while True:
        for name, process in zip(("api", "worker", "web"), processes, strict=True):
            return_code = process.poll()
            if return_code is not None:
                print(f"{name} exited with status {return_code}; stopping the other processes.", flush=True)
                stop_processes()
        time.sleep(0.5)
except KeyboardInterrupt:
    stop_processes()
