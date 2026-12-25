# -*- coding: utf-8 -*-
"""joint_engine_test.py — 联合引擎回归：真实 HTTP 提交、路由分发、上限与失败留痕。"""
import http.server
import json
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from hippo1.joint_engine import (JointEngineError, OpenAICompatibleBackend,
                                 collect_tasks, main as joint_main, run_joint)

CALLS = []


class Stub(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(n).decode("utf-8"))
        CALLS.append({"path": self.path, "auth": self.headers.get("Authorization"),
                      "body": body})
        raw = json.dumps({"choices": [{"message": {"content": "候选：来自本地桩后端"}}]},
                         ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *args):
        pass


def main() -> int:
    store = {
        "items": {
            "a@1": {"text": "因为所以，机制与阈值共同决定结果。",
                    "engine_route": ["math-principles", "model-reasoning"]},
            "b@1": {"text": "接口解耦与缓存设计需要看一致性边界。",
                    "engine_route": ["programmer-common-sense"]},
            "c@1": {"text": "未路由条目"},
        },
        "engine_cross_routes": [{"from": "a@1", "to": "b@1", "engine": "model-reasoning",
                                 "reason": "跨条目因果待验证"}],
    }
    tasks = collect_tasks(store)
    assert len(tasks) == 4 and tasks[-1]["kind"] == "cross", tasks
    assert collect_tasks(store, only_engines=["math-principles"]) == [tasks[0]]

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Stub)
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    try:
        url = f"http://127.0.0.1:{srv.server_port}/v1"
        backend = OpenAICompatibleBackend(base_url=url, model="stub-model", api_key="stub-key")
        rep = run_joint(store, backend, max_calls=2, max_chars=500)
        assert rep["routed_tasks"] == 4 and rep["selected"] == 2 and rep["skipped_by_limit"] == 2
        assert rep["summary"] == {"ok": 2, "error": 0}
        assert len(CALLS) == 2 and CALLS[0]["path"] == "/v1/chat/completions"
        assert CALLS[0]["auth"] == "Bearer stub-key"
        assert CALLS[0]["body"]["model"] == "stub-model"
        assert "数理原理" in CALLS[0]["body"]["messages"][0]["content"]
        assert "通用推理" in CALLS[1]["body"]["messages"][0]["content"]
        assert "stub-key" not in json.dumps(rep, ensure_ascii=False)

        # 全量跑：跨条目任务也真实提交，且带两段原文
        before = len(CALLS)
        rep2 = run_joint(store, backend, max_calls=0, max_chars=500)
        assert len(CALLS) - before == 4 and rep2["summary"] == {"ok": 4, "error": 0}
        assert "编程常识" in CALLS[before + 2]["body"]["messages"][0]["content"]
        assert "[A]" in CALLS[-1]["body"]["messages"][1]["content"]
    finally:
        srv.shutdown()
        srv.server_close()

    # 无后端：明确报错，不伪造结果
    import os
    saved = {k: os.environ.pop(k, None) for k in
             ("HIPPO_JOINT_BASE_URL", "HIPPO_JOINT_MODEL", "HIPPO_JOINT_API_KEY")}
    try:
        try:
            run_joint(store, OpenAICompatibleBackend())
            raise AssertionError("未配置后端应报错")
        except JointEngineError as exc:
            assert "未配置" in str(exc)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "s.json"
            p.write_text(json.dumps(store, ensure_ascii=False), encoding="utf-8")
            assert joint_main(["--store", str(p), "--dry-run"]) == 0
            assert joint_main(["--store", str(p)]) == 2
    finally:
        for k, v in saved.items():
            if v is not None:
                os.environ[k] = v
    print("joint_engine_test OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
