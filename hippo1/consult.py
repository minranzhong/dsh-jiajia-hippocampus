r"""consult.py —— 第二十四层·调用分档路由（项目约定（12-10）：接上三引擎、
设计好档位，区分什么时候调用海马体）

档位线全部来自 calibrate_gears.py 实测分布（12-10），不发明新数：
  gear1 字面档  ngram top1 cos ≥ 0.85（B类下界 0.856）→ 直接命中
  gear2 语义档  sem top1 cos ≥ 0.95（B类下界 0.947）→ 命中
  gear3 判定档  max cos ∈ [0.30, 0.85)（A同义/C无关重叠灰带）
                → 0.5B 裁决"是否一回事"（千轮 100% 一致、20ms/轮）
  gear4 静默档  全引擎 < 0.30（C类上界 0.302，同 G2 阈）
                → 无关输入，不调海马体——这就是"什么时候调用"的机器答案
  gear5 升级档  0.5B 答不确定/服务不可用 → 交人（报而不裁）
纪律：0.5B 注入为 callable（serve 轮接 OllamaMuscle），内核不直连进程；
      进判定前调用方须预热（60s 超时掐冷启动教训）。
"""
from __future__ import annotations

import time
from typing import Callable, Optional, Sequence

from .encoder import cosine
from .vector_store import VectorStore

LINE_LITERAL = 0.85      # ngram 字面档（实测 B 下界）
LINE_SEM = 0.95          # sem 语义档（实测 B 下界）
LINE_NOISE = 0.30        # 静默线（实测 C 上界 ≈ G2 阈）


def consult(query: str, vs: VectorStore,
            sem=None, ollama_ask: Optional[Callable[[str], str]] = None,
            topk: int = 5) -> dict:
    """按档路由一次咨询。返回 {gear, verdict, top, ms}。"""
    t0 = time.time()
    from .semtable import BuiltinSemEncoder
    sem = sem or BuiltinSemEncoder()
    qn = vs.enc.encode(query)
    qs = sem.encode(query)
    scored = []
    for t, it in vs.tidy.data.items():
        nv = it.get("vec") or vs.enc.encode(t)
        if len(nv) != len(qn):
            # 存量 vec 与当前引擎不同宇宙（ngram128 vs sem28——千问
            # 双仓问题实锤案）：现算不硬配，维度诚实
            nv = vs.enc.encode(t)
        cn = float(cosine(qn, nv))
        cs = float(cosine(qs, sem.encode(t)))
        scored.append((t, cn, cs, it))
    if not scored:
        return {"gear": 4, "verdict": "仓空，不召", "top": [],
                "ms": round((time.time() - t0) * 1000, 1)}
    scored.sort(key=lambda x: -max(x[1], x[2]))
    top = [(t[:60], round(cn, 3), round(cs, 3), it.get("source", "?"))
           for t, cn, cs, it in scored[:topk]]
    best_n = max(s[1] for s in scored)
    best_s = max(s[2] for s in scored)
    best = scored[0]

    # 吸附引擎名如实标注（换磁铁＝换吸附向量宇宙；坐标层 sem 列仍独立）
    _ename = getattr(vs.enc, "name", "ngram")
    if best_n >= LINE_LITERAL:
        gear, verdict = 1, f"字面命中（{_ename} {best_n:.3f}≥{LINE_LITERAL}）"
    elif best_s >= LINE_SEM:
        gear, verdict = 2, f"语义命中（sem {best_s:.3f}≥{LINE_SEM}）"
    elif max(best_n, best_s) >= LINE_NOISE:
        if ollama_ask is None:
            gear, verdict = 5, ("灰带但判定引擎未接入——交人"
                                f"（max cos {max(best_n, best_s):.3f}）")
        else:
            # 判定 prompt＝judge_calibrate.py 校准过的格式（5/6；
            # 旧"问句/仓内最近条目"体系统性答是——prompt 也是工程件）
            ask = ("判断两句话是否说同一件事。只回答一个字。\n"
                   f"话A：{query[:100]}\n话B：{best[0][:100]}\n"
                   "回答（是/否）：")
            ans = (ollama_ask(ask) or "").strip()
            if ans.startswith("是"):
                gear, verdict = 3, f"0.5B 判同事（{ans[:12]}）→ 海马体命中"
            elif ans.startswith("不确定"):
                gear, verdict = 5, "0.5B 不确定 → 交人"
            else:
                gear, verdict = 4, f"0.5B 判无关（{ans[:12]}）→ 不召"
    else:
        gear, verdict = 4, (f"全引擎低于噪声线"
                            f"（max {max(best_n, best_s):.3f}<{LINE_NOISE}）")
    return {"gear": gear, "verdict": verdict, "top": top if gear in
            (1, 2, 3) else [], "raw_top": top[:2],
            "ms": round((time.time() - t0) * 1000, 1)}
