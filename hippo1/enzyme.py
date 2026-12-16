r"""enzyme.py —— 第十二层·催化酶（壳酶：低覆盖文本里挖高频未知结构词→抗原→表位归并→酶/翻译/potency；实验原料，生产低覆盖挖掘并入 suspects C2）

设计原理（自适应免疫的工程翻译）：
  · 抗原＝未知模式：低覆盖文本里反复出现的词表外字串；
  · 共振＝共现归纳：抗原的"频率 × 低浓度偏向 × 上下文签名"——
    不需要先懂语义，未知符号的规律分布本身就是信号；
  · 表位归并：签名相似（共现 Jaccard）的变体并成一个酶位点
    （合龙/合拢式写法＝同一抗原）；
  · 酶＝pattern→标识 的映射候选；**语义命名留给大模型**（一次），
    命名后酶即成为可复用资产；
  · 翻译＝按酶剥离/替换标记 → 重算覆盖率；
  · 活性（potency）＝救回率：低覆盖段经翻译后转合格的比例——
    酶好坏用数字判，不用感觉判。

纯通用算法：不内置任何目标语料的知识，可直接用于任何新符号系统。

状态声明（I 裁决 2026-12-10）：未导出、无 CLI、未接主链——低覆盖挖掘职责自 v1.22 起由 suspects C2 承当；本件保留作词级挖掘与 potency 度量的实验原料。
"""
from __future__ import annotations

import re
from collections import Counter
from typing import Dict, List, Sequence

WORD = re.compile(r"[\u4e00-\u9fff]{2,4}")
BRACKET = re.compile(r"【[^】]*】|\[[^\]]*\]|（[^）]*）")


class Antigen:
    __slots__ = ("pat", "freq", "low_hits", "ctx", "bracket_ratio", "variants")

    def __init__(self, pat: str):
        self.pat = pat          # 字串形态
        self.freq = 0           # 总频
        self.low_hits = 0       # 出现在低覆盖段落的次数
        self.ctx: Counter = Counter()   # 上下文共现签名
        self.bracket_ratio = 0.0        # 处于括号/方括注结构内的比例
        self.variants: Counter = Counter()


class Enzyme:
    """一把酶：若干酶位点（pattern→标识候选）。"""

    def __init__(self, sites: List[dict], corpus: str = ""):
        self.sites = sites            # [{pattern,freq,low_ratio,ctx_top,opcode}]
        self.corpus = corpus          # 酶系指纹：为谁而合成

    def translate(self, text: str) -> str:
        """剥离已判定为标签的位点（opcode 以 tag: 开头的），其余保留。"""
        out = text
        for s in self.sites:
            if (s.get("opcode") or "").startswith("tag:"):
                out = out.replace(s["pattern"], " ")
        return re.sub(r"\s+", " ", out).strip()


def mine(paras: Sequence[str], coverage_fn, lex: set,
          min_freq: int = 3, top: int = 60) -> List[Antigen]:
    """诱导：在低覆盖段里挖未知高频模式（抗原候选）。"""
    low = [p for p in paras if coverage_fn(p) < 0.3]
    if not low:
        return []
    all_ctx = Counter()
    for p in paras:
        for w in WORD.findall(p):
            all_ctx[w] += 1
    ag: Dict[str, Antigen] = {}
    for p in paras:
        is_low = coverage_fn(p) < 0.3
        toks = WORD.findall(p)
        brack = "".join(BRACKET.findall(p))
        for i, w in enumerate(toks):
            if w in lex or len(w) < 2:
                continue
            a = ag.setdefault(w, Antigen(w))
            a.freq += 1
            if is_low:
                a.low_hits += 1
            if w in brack:
                a.bracket_ratio += 1
            for nb in toks[max(0, i - 2):i] + toks[i + 1:i + 3]:
                if nb != w:
                    a.ctx[nb] += 1
    cands = [a for a in ag.values() if a.freq >= min_freq]
    # 共振分：频率 × 低覆盖偏向（相对全体段的富集度）
    n_low = len(low)
    for a in cands:
        bias = (a.low_hits / max(1, a.freq)) / (n_low / len(paras))
        a.variants["score"] = round(a.freq * min(bias, 3.0), 2)
    cands.sort(key=lambda x: -x.variants["score"])
    return cands[:top]


def epitope_merge(antigens: List[Antigen], jac: float = 0.6) -> List[dict]:
    """表位归并：共现签名 Jaccard 高的抗原并成同一位点。"""
    sites: List[dict] = []
    used = set()
    for i, a in enumerate(antigens):
        if i in used:
            continue
        group = [a]
        ka = set(list(a.ctx)[:8])
        for j in range(i + 1, len(antigens)):
            if j in used:
                continue
            b = antigens[j]
            kb = set(list(b.ctx)[:8])
            inter = len(ka & kb)
            union = len(ka | kb) or 1
            if inter / union >= jac:
                group.append(b)
                used.add(j)
        tot = sum(g.freq for g in group)
        lowt = sum(g.low_hits for g in group)
        ctx_top = Counter()
        for g in group:
            ctx_top.update(g.ctx)
        sites.append({
            "pattern": max(group, key=lambda g: g.freq).pat,
            "variants": [g.pat for g in group if g.pat !=
                         max(group, key=lambda g: g.freq).pat],
            "freq": tot, "low_hits": lowt,
            "low_ratio": round(lowt / tot, 2),
            "bracket": round(sum(g.bracket_ratio for g in group) / tot, 2),
            "ctx_top": [w for w, _ in ctx_top.most_common(6)],
            "score": round(sum(g.variants["score"] for g in group), 1),
            "opcode": None,   # 等大模型命名：tag:xxx / concept:xxx
        })
    return sites


def potency(before: List[bool], after: List[bool]) -> dict:
    """活性＝救回率：before/after 为该段是否低覆盖的判决列表。"""
    rescued = sum(1 for b, a in zip(before, after) if b and not a)
    still = sum(1 for b, a in zip(before, after) if b and a)
    return {"rescued": rescued, "still_low": still,
            "potency": round(rescued / max(1, rescued + still), 3)}
