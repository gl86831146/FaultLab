"""Run the Vue browser check using a temporary corpus and loopback-only service."""
import os
import socket
import secrets
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import uvicorn

HERE = Path(__file__).resolve().parent
os.chdir(HERE.parent)
sys.path.insert(0, str(HERE.parent))
os.environ["FAULTLAB_OFFLINE"] = "1"
os.environ.pop("DEEPSEEK_API_KEY", None)
from app import app
import knowledge
from account_lab import store
from workflow_lab import router as workflow
from training_lab import store as training
from rag_lab import evaluate
from answer_lab import core as answers


def main():
    assert (HERE / "dist/index.html").is_file(), "Run npm run build first"
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock:
        workflow.DIR = Path(tmp) / "workflows"
        workflow.DIR.mkdir()
        training.DIR = Path(tmp) / "models"
        evaluate.DIR = Path(tmp) / "evaluations"
        answers.DIR = Path(tmp) / "reviews"
        knowledge.ROOT = Path(tmp)
        store.DB = Path(tmp) / "accounts.sqlite3"
        knowledge.index = knowledge.Index()
        knowledge.ingest("example.txt", ["柴油机微弱故障检测使用多变量统计监测。柴油机状态监测与故障检测。"], "通用")
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(.05)
            assert server.started
            env = dict(os.environ, TEST_PORT=str(sock.getsockname()[1]))
            env['TEST_ACCOUNT_PASSWORD'] = secrets.token_hex(16)
            store.credentials('vue_test',env['TEST_ACCOUNT_PASSWORD'],'setup')
            subprocess.run(["node", "check.mjs"], cwd=HERE, env=env, check=True, timeout=240)
        finally:
            server.should_exit = True
            thread.join(5)


if __name__ == "__main__":
    main()
