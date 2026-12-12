r"""gating.py —— T2 状态层：胆碱能门控两态（生物原理翻译清单 T2）

生物依据：乙酰胆碱高＝海马偏向**编码新经验**；低＝偏向**检索与巩固**。
一个化学开关决定"现在吸收还是现在整理"。

工程形态（离散两态，正交可测——不模拟连续调制）：
  · `encode` 态：整理类操作（sweep/smelt/relate/distill/reconcile）**挂起入队**，
    不打断思考状态——既定纪律"不为小事打断推理注意力"的机制化；
  · `consolidate` 态：队列统一清账（flush），睡眠/蒸馏/核对都在这个态跑。
  切换点＝任务边界，不由碎片触发。
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import List

MODES = ("encode", "consolidate")
CONSOLIDATE_OPS = ("sweep", "sleep", "smelt", "relate", "distill",
                   "reconcile", "replay", "decay")


class Gate:
    """会话级两态门控。状态与挂起队列落盘——重启不丢账。"""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.mode = "encode"
        self.since = time.strftime("%Y-%m-%d %H:%M")
        self.queue: List[dict] = []
        if self.path.is_file():
            d = json.loads(self.path.read_text(encoding="utf-8"))
            m = d.get("mode", "encode")
            # 云端审计：状态文件被写坏时非法 mode 会一路传染——加载处即校验
            self.mode = m if m in MODES else "encode"
            self.since = d.get("since", self.since)
            q = d.get("queue", [])
            self.queue = q if isinstance(q, list) else []

    def _save(self) -> None:
        from .replay import _atomic_write      # 原子写：中断不毁状态文件
        _atomic_write(self.path, json.dumps(
            {"mode": self.mode, "since": self.since, "queue": self.queue},
            ensure_ascii=False, indent=1) + "\n")

    def set_mode(self, mode: str) -> dict:
        if mode not in MODES:
            raise ValueError(f"mode 只能是 {MODES}")
        self.mode, self.since = mode, time.strftime("%Y-%m-%d %H:%M")
        self._save()
        return {"mode": mode, "since": self.since, "queued": len(self.queue)}

    def allow(self, op: str, **args) -> dict:
        """整理类操作问一句能不能跑：encode 态挂起入队，consolidate 态放行。"""
        if op not in CONSOLIDATE_OPS:
            return {"run": True, "op": op, "reason": "非整理类操作不受门控"}
        if self.mode == "consolidate":
            return {"run": True, "op": op, "reason": "巩固态放行"}
        self.queue.append({"op": op, "args": args,
                           "at": time.strftime("%m-%d %H:%M")})
        self._save()
        return {"run": False, "op": op, "queued": len(self.queue),
                "reason": "encode 态不打断思考——已挂起，收工 flush 清账"}

    def flush(self) -> List[dict]:
        """切到巩固态并取出全部挂起项（调用方逐项执行）。"""
        out, self.queue = self.queue, []
        self.mode = "consolidate"
        self._save()
        return out
