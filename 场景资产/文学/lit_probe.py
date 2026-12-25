r"""lit_probe.py —— 文学暗层探测五器（包版工具，作者 12-11 缺口补齐）

用法：python lit_probe.py <文本文件> [--lit 词表路径]
五器：①伏笔复现（意象跨场景链）②言行张力（说vs做段号并列）
③借词点名（《》引语）④主观断言密度（角色自我判断计数）
⑤留白普查（负空间五指标：断言0角色/意象链断点/时间跳段/
   悬空源头/窗口词）——数"没有什么"。
输出全带段号，只报证据不装懂（解读交主脑）。
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

MOTIFS = ["海洋", "门", "落叶", "灯", "影子", "心跳", "枕头", "晴天",
          "雨", "雪", "风", "窗", "钟", "路"]
SAID_K = ("说", "回", "告诉", "答", "喊", "喃喃", "转述", "否认", "承诺")
DONE_K = ("出现", "等", "跟", "点头", "应允", "没有落后", "保持", "跟着",
          "跟着走", "看着")
SUBJ = ("心想", "想着", "觉得", "估计", "判断", "认为", "应该是",
        "确认了", "印证", "看来", "知道")
WINDOW = ("现在", "暂时", "还没", "以后", "回头", "再说", "下次")
DANGLE = ("是谁", "为什么", "原来", "当年", "那件事", "声音")
TIME_JUMP = ("几年", "多年", "后来", "从那以后", "再也没")


def probe(text_path: str, chars: list[str] | None = None):
    paras = [p.strip() for p in Path(text_path).read_text("utf-8").split("\n\n")
             if len(p.strip()) >= 20]
    names = chars or []
    out = {"paras": len(paras)}

    # ① 伏笔复现
    motif = defaultdict(list)
    for i, p in enumerate(paras, 1):
        for m in MOTIFS:
            if m in p:
                motif[m].append(i)
    out["motifs"] = {m: ls for m, ls in motif.items() if len(ls) >= 2}

    # ② 言行张力（按角色并列）
    said, done = defaultdict(list), defaultdict(list)
    for i, p in enumerate(paras, 1):
        hit = next((n for n in names if n in p), None)
        if not hit:
            continue
        if any(k in p for k in SAID_K) and any(k in p for k in ("不", "别", "没")):
            said[hit].append(i)
        if any(k in p for k in DONE_K) and not any(q in p for q in ("：“", "”")):
            done[hit].append(i)
    out["tension"] = {n: {"said": said[n], "done": done[n]}
                      for n in names if said[n] or done[n]}

    # ③ 借词点名
    out["quoted"] = [(i, m) for i, p in enumerate(paras, 1)
                     for m in re.findall(r"《[^》]{1,20}》", p)]

    # ④ 主观断言密度
    cnt = Counter()
    for p in paras:
        hit = next((n for n in names if n in p), None)
        if hit and any(k in p for k in SUBJ):
            cnt[hit] += 1
    out["assertion"] = dict(cnt)

    # ⑤ 留白普查（负空间五指标）
    blank = {}
    if names:
        zero = [n for n in names if cnt.get(n, 0) == 0]
        blank["内心零字角色"] = zero
    for m, ls in out["motifs"].items():
        if len(ls) >= 2:
            gap = max(b - a for a, b in zip(ls, ls[1:]))
            if gap >= len(paras) * 0.4:
                blank.setdefault("意象链断点", []).append((m, ls, gap))
    tj = [i for i, p in enumerate(paras, 1)
          if any(k in p for k in TIME_JUMP)]
    if tj:
        blank["时间跳段"] = tj
    dg = [i for i, p in enumerate(paras, 1)
          if any(k in p for k in DANGLE) and "？" in p]
    if dg:
        blank["悬空源头"] = dg
    wd = [i for i, p in enumerate(paras, 1)
          if any(k in p for k in WINDOW) and any(s in p for s in SAID_K)]
    if wd:
        blank["窗口词(留门话)"] = wd
    out["negative_space"] = blank
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    names = sys.argv[2:] if len(sys.argv) > 2 else None
    r = probe(sys.argv[1], names)
    print(json.dumps(r, ensure_ascii=False, indent=1))
