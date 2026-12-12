r"""memory_manager.py —— 记忆管理器（第二十六层·服务管理层）

记忆侧统一入口：日志/热记忆/召回/巩固(梦)/遗忘曲线。
治理原则内置：不常驻（dream 单发）、删除需点名、可回访才配存在。
"""
from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path


class MemoryManager:
    """记忆治理统一门面。

    用法：
        mm = MemoryManager(workspace_dir)     # 记忆根
        mm.log("做了什么")                     # 今日日志（append-only）
        mm.recall("关键词")                    # 跨日检索
        mm.hot_get()/mm.hot_set(entries)       # 热记忆（人格/指针/任务）
        mm.dream(store_manager, stores=[...])  # 巩固一轮即退（不常驻）
        mm.curve()                             # 遗忘曲线：活跃/老化/待忘
    """

    def __init__(self, base_dir):
        self.base = Path(base_dir)
        self.logs = self.base / ".dsh-memory"
        self.logs.mkdir(parents=True, exist_ok=True)

    # ── 日志（append-only，绝不覆盖）─────────────────────
    def _today(self):
        return self.logs / f"{time.strftime('%Y-%m-%d')}.md"

    def log(self, note: str) -> str:
        p = self._today()
        line = f"- {time.strftime('%H:%M')} {note}\n"
        with open(p, "a", encoding="utf-8") as f:
            f.write(line)
        return str(p)

    def recall(self, keyword: str, limit: int = 8) -> list:
        hits = []
        for f in sorted(self.logs.glob("*.md"), reverse=True):
            for ln in f.read_text("utf-8", errors="ignore").splitlines():
                if keyword in ln:
                    hits.append({"date": f.stem, "line": ln.strip()[:120]})
                    if len(hits) >= limit:
                        return hits
        return hits

    # ── 热记忆（三样：人格/指针/当前任务；不过夜）──────────
    def hot_get(self) -> dict:
        p = self.base / "hot-memory.json"
        return json.loads(p.read_text("utf-8")) if p.is_file() else \
            {"persona": [], "pointers": [], "current": []}

    def hot_set(self, section: str, entries: list) -> dict:
        if section not in ("persona", "pointers", "current"):
            return {"ok": False, "reason": "热记忆只容三区"}
        d = self.hot_get()
        d[section] = entries
        p = self.base / "hot-memory.json"
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), "utf-8")
        tmp.replace(p)
        return {"ok": True}

    # ── 巩固（单发即退——主人明令不常驻）───────────────────
    def dream(self, sm, stores: list, rounds: int = 200) -> dict:
        """对指定库各跑 sleep(rounds)，汇总指纹无损判定。跑完即退。"""
        out = {}
        for name in stores:
            try:
                vs = sm.open(name)
                before = vs.fingerprint() if hasattr(vs, "fingerprint") \
                    else None
                vs.sleep(rounds)
                vs.save()
                after = vs.fingerprint() if hasattr(vs, "fingerprint") \
                    else None
                out[name] = {"ok": True,
                             "无损": (before == after) if before else "n/a",
                             "rounds": rounds}
            except Exception as e:
                out[name] = {"ok": False, "reason": str(e)[:80]}
        return out

    # ── 遗忘曲线（count/age→活跃/老化/待忘）────────────────
    def curve(self, vs, stale_days: int = 60) -> dict:
        now = datetime.now()
        buckets = {"活跃": 0, "一般": 0, "老化": 0, "待忘候选": 0}
        for t, it in vs.tidy.data.items():
            c = it.get("count", 1)
            age = stale_days + 1
            src = str(it.get("turn", ""))
            try:
                age = (now - datetime.fromisoformat(
                    it.get("seen", now.isoformat()))).days
            except (ValueError, TypeError):
                pass
            score = c - (age / max(stale_days, 1))
            if score >= 2:
                buckets["活跃"] += 1
            elif score >= 1:
                buckets["一般"] += 1
            elif score >= 0:
                buckets["老化"] += 1
            else:
                buckets["待忘候选"] += 1
        buckets["注"] = "待忘只是候选——删除必须主人逐次点头，永不自动删"
        return buckets
