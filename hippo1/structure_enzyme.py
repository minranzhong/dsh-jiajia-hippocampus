r"""structure_enzyme.py —— 结构酶（壳酶机械层 · 可运行版 v1，2026-12-15 新写）

零理解、纯形态/规则，把「壳」按剥离差分（下游不变量）分成最直接的正交级：
  0 = 自声明壳（name= 属性 / automatically generated 头句）—— 读标识；
  1 = 毫无联系（包裹式）：剥了无损 → 丢，计数留档；
  2 = 半依赖（属性式/标签值）：剥了丢属性，值抽成标签；
  3 = 完全依赖（语法成分/壳核共生）：剥了不可寻址/读不出 → 不许拆。

识别次序（路0 → 路1 → 路2）：
  路0 自声明：壳自带身份证；路1 规则表：固定模板（人工走查来源）；
  路2 形态直判兜底：只对路0/1 全未命中的段落，按 FORM 顺序首个命中即止，
  一律 unconfirmed → 慢路复核（纯形态给候选级，不判死）。
高频＝壳：按规格书只出现一次的模式按内容处理（本脚本计数如实报，供人判频）。

壳链（压栈）：嵌套壳按括号栈记级串（内向外，如 2-2、3-2-0、1）；
  family_key = 壳链串（链相等＝同一套逻辑的产物，零成本同族）；
  chain_heavy = 链长≥4 或连续三个 2（2-2-2）→ 进慢路优先复核（警戒不是结论）。

本模块是独立可运行脚本（python -m hippo1.structure_enzyme --text/--file），
不改 organize 主链；供单体识别/后续接线（类合法性的一个正交实现）。

主用途（项目约定（2026-12-15））：**给库（长期池给库整理）用**——把库条目里的结构件/壳
按 0/1/2/3 正交标准判级、出壳链与族键，让库变得合法、标准；也能给其他需要的地方用。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

LEVEL_NAMES = {0: "自声明壳", 1: "毫无联系（包裹式，剥了无损→丢）",
               2: "半依赖（属性式/标签值，剥了丢属性→值抽成标签）",
               3: "完全依赖（语法成分/壳核共生，剥了不可寻址→不许拆）"}

# ── 路0 自声明（带身份证）──
SELF = [
    ("memory_file", r'<runtime-memory-file name="([^"]+)"', "source:属性自声明"),
    ("checkpoint", r"This is an automatically generated checkpoint",
     "origin:frontend-checkpoint"),
]

# ── 路1 规则表（固定模板；每条有人工走查来源）──
# (名, 正则, 级, 标识, 来源)
RULES = [
    ("runtime_ctx", r"^Current runtime context\.", 2,
     "layer:runtime", "人工走查#1"),
    ("memory_proto", r"^MNEMON RUNTIME MEMORY PROTOCOL", 2,
     "directive:memory-discipline", "人工走查#2"),
    ("trunc_placeholder", r"[…\.]{1,3}\(截断,?完整内容", 2,
     "state:truncated|action:memory_recall", "人工走查#7"),
    ("seal_stamp", r"\[铭文\s*·\s*每轮提醒\s+(\d{4}-\d\d-\d\d)\]", 0,
     "layer:panel|date:自声明", "人工走查#6"),
    ("mnemon_directive", r"^\[MNEMON\]", 2,
     "directive:recall-policy", "人工走查#8"),
    ("job_notice", r"^background job \S+ .*\[status: \w+", 0,
     "speaker:runtime|event:job", "人工走查#10"),
    ("bracket_head", r"【[^】]{2,14}】", 2,
     "category:条目标题", "人工走查#5"),
    ("splitter", r"§", 3,
     "splitter:entry-boundary(剥则不可寻址)", "人工走查#4"),
]

# ── 路2 形态直判（只对路0/1 全未命中；按顺序首个命中即止）──
# (名, 正则, 级, 语义)
FORM = [
    ("attr_form", r"^[^（）()【】\n]{0,12}[:：]\s?\S", 2,
     "属性式「键:值」——半依赖"),
    ("paren_mod", r"[，,]\s?（[^）]{1,8}）\s?$", 3,
     "句尾修饰/依存——完全依赖"),
    ("bracket_any", r"（[^）]{1,10}）|\([^)]{1,10}\)|「[^」]{1,10}」", 1,
     "普通包裹——毫无联系（可丢）"),
]

BRACKET_PAIRS = {"（": "）", "(": ")", "「": "」", "『": "』", "【": "】",
                 "[": "]", "{": "}", "<": ">"}


def classify_shell(text: str):
    """单段文本的壳判定（路0→路1→路2 首个命中）；不是壳返回 None。"""
    for name, pat, ident in SELF:
        m = re.search(pat, text)
        if m:
            return {"via": "路0", "name": name, "level": 0,
                    "identifier": ident, "matched": m.group(0)[:40],
                    "unconfirmed": False}
    for name, pat, lv, ident, src in RULES:
        m = re.search(pat, text)
        if m:
            return {"via": "路1", "name": name, "level": lv,
                    "identifier": ident, "matched": m.group(0)[:40],
                    "source": src, "unconfirmed": False}
    for name, pat, lv, why in FORM:
        m = re.search(pat, text)
        if m:
            return {"via": "路2", "name": name, "level": lv,
                    "identifier": "", "matched": m.group(0)[:40],
                    "why": why, "unconfirmed": True}
    return None


def _bracket_level(text: str, open_ch: str):
    """给一个括号壳本身定级（用于壳链）：先走 classify_shell；无命中按形态保底。"""
    hit = classify_shell(text)
    if hit is not None:
        return hit["level"], hit["name"]
    if open_ch in "【[{":
        return 2, "bracket_container"
    return 1, "bracket_wrap"


def shell_chains(text: str):
    """括号栈（压栈）求嵌套壳链：内向外级串。返回链列表（链相等即同族）。"""
    stack, spans = [], []
    for i, ch in enumerate(text):
        if ch in BRACKET_PAIRS:
            stack.append((ch, i))
        elif ch in BRACKET_PAIRS.values():
            for j in range(len(stack) - 1, -1, -1):
                och, opos = stack[j]
                if BRACKET_PAIRS[och] == ch:
                    del stack[j:]
                    spans.append((opos, i))
                    break
    spans.sort()
    # 建父子关系：父＝包含它的最小外层
    nodes = []
    for (a, b) in spans:
        parent = None
        for k, (a2, b2) in enumerate(spans):
            if (a2, b2) != (a, b) and a2 <= a and b <= b2:
                if parent is None or (a2 >= spans[parent][0] and b2 <= spans[parent][1]):
                    parent = k
        nodes.append({"start": a, "end": b, "parent": parent})
    children = {i: [] for i in range(len(spans))}
    for i, n in enumerate(nodes):
        if n["parent"] is not None:
            children[n["parent"]].append(i)
    out = []
    for i, n in enumerate(nodes):
        if children[i]:
            continue
        # 叶壳→根，内向外
        levels, cur = [], i
        while cur is not None:
            a, b = spans[cur]
            lv, nm = _bracket_level(text[a:b + 1], text[a])
            levels.append(lv)
            cur = nodes[cur]["parent"]
        chain = "-".join(map(str, levels))
        out.append({"chain": chain, "family_key": chain,
                    "chains_heavy": (len(levels) >= 4 or "2-2-2" in chain),
                    "span": [n["start"], n["end"]],
                    "text": text[n["start"]:n["end"] + 1][:60]})
    return out


def analyze_document(text: str):
    """逐段（按行）识别与计数：复刻壳酶机械层首版的统计口径＋壳链。"""
    paras = [p.strip() for p in text.splitlines() if p.strip()]
    hits, levels, samples = Counter(), Counter(), {}
    per_para, chains = [], []
    for p in paras:
        any0or1 = False
        for name, pat, lv, ident, src in RULES:
            if re.search(pat, p):
                hits[name] += 1
                levels[lv] += 1
                samples.setdefault(name, p[:70])
                any0or1 = True
        for name, pat, ident in SELF:
            if re.search(pat, p):
                hits[name] += 1
                levels[0] += 1
                samples.setdefault(name, p[:70])
                any0or1 = True
        form_hit = None
        if not any0or1:
            for name, pat, lv, why in FORM:
                if re.search(pat, p):
                    hits[name] += 1
                    levels[lv] += 1
                    samples.setdefault(name, p[:70])
                    form_hit = {"name": name, "level": lv, "why": why}
                    break
        ch = shell_chains(p)
        for c in ch:
            c["turn_text"] = p[:40]
        chains.extend(ch)
        per_para.append({"text": p[:70], "form_fallback": form_hit,
                         "unconfirmed": bool(form_hit), "chains": ch})
    fam = Counter(c["family_key"] for c in chains)
    return {"paragraphs": len(paras), "shells": dict(hits.most_common()),
            "level_dist": {str(k): levels[k] for k in sorted(levels)},
            "level_names": {str(k): v for k, v in LEVEL_NAMES.items()},
            "unconfirmed_paras": sum(1 for x in per_para if x["unconfirmed"]),
            "chain_count": len(chains), "chain_families": dict(fam),
            "chain_heavy": [c for c in chains if c["chains_heavy"]],
            "chains": chains, "per_para": per_para}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="structure_enzyme",
                                 description="结构酶（壳酶机械层）：壳按 0/1/2/3 正交依赖级 + 壳链压栈识别")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--text", help="一段文本")
    g.add_argument("--file", help="逐行文本文件")
    ap.add_argument("--json", action="store_true", help="输出完整 JSON（默认也输出 JSON，保留兼容）")
    ap.add_argument("--single", action="store_true", help="只做单段 classify_shell")
    args = ap.parse_args(argv)
    if args.text is not None:
        text = args.text
    else:
        text = Path(args.file).read_text(encoding="utf-8")
    if args.single:
        res = classify_shell(text)
        res = {"text": text[:70], "classify": res,
               "chains": shell_chains(text)}
    else:
        res = analyze_document(text)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
