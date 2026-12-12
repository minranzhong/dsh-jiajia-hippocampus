r"""crossmerge.py —— 第十七层·跨会话提炼（海马体自己合并，佳佳只决策修改）

分工定纲（主人纠正）：跨会话的提炼是**海马体机制的活**——
全局哈希并条、count 跨会话累加、线程/reality/落位按规则归并；
产物（总账）交佳佳**决策与修正**（合并错了改、该并不并的标出），
佳佳不做原始提炼。

合并规则（全机械，可复算）：
  · 键＝内容核全文 md5（与 S5 会话内去重同一把尺，只是升到全局）；
  · count＝出现的会话数（fork 冗余自动消解；跨会话重复＝最强显著性）；
  · sids＝出现会话列表（可回详情页逐条对表）；
  · threads＝并集；reality＝取权重最高（已应用>假设>陈述>发言）；
  · land＝首个非空；cov＝取最大（同一内容在不同会话的截断长度不同，
    取最能读的那次为准）。
"""
from __future__ import annotations

import hashlib
from typing import Dict, List

# 现实权重全值显式声明（L 补装）：未知态留 0 带可被 C7/人审暴露；
# 虚构/设定取负——真实发言必须胜过剧本台词，设定连场景事件都不算。
REALITY_RANK = {"已应用": 4, "假设": 3, "陈述": 2, "发言": 1,
               "虚构": -1, "设定": -2}


def merge(libs: Dict[str, List[dict]]) -> Dict:
    """libs: {sid: cores[]} → 总账。"""
    merged: Dict[str, dict] = {}
    for sid, cores in libs.items():
        for c in cores:
            k = hashlib.md5(c["text"].encode("utf-8")).hexdigest()[:12]
            if k not in merged:
                m = dict(c)
                m["sids"] = [sid]
                m["count"] = 1
                m.pop("rid", None)
                merged[k] = m
                continue
            m = merged[k]
            if sid not in m["sids"]:
                m["sids"].append(sid)
            m["count"] += 1
            m["threads"] = sorted(set(m.get("threads", []))
                                  | set(c.get("threads", [])))
            if REALITY_RANK.get(c.get("reality", "发言"), 0) > \
                    REALITY_RANK.get(m.get("reality", "发言"), 0):
                m["reality"] = c["reality"]
            if not m.get("land") and c.get("land"):
                m["land"] = c["land"]
            m["cov"] = max(m.get("cov", 0), c.get("cov", 0))
    items = sorted(merged.values(), key=lambda x: (-x["count"],
                                                   -x.get("cov", 0)))
    for i, it in enumerate(items):
        it["mid"] = i
    return {"items": items,
            "stats": {"before": sum(len(v) for v in libs.values()),
                      "after": len(items),
                      "sessions": len(libs)}}
