r"""suspects.py —— 第十八层·疑似结构隔离区（未被识别格式的候补间）

纪律（项目约定）：疑似结构**收而不显**——不进正账、不进召回、不干扰
任何自动流程；只留可点开的入口，AI/人进去看证据自主判定。
"有时候确实是假记忆"——所以本区不预设身份，判定才出区，判前永远安静躺着。

收录判据（节律引擎双判据的候补间，纯算术零内容知识）：
  A 高频变体族：轮数比 ≥RHYTHM_ROUND_RATIO 但全文变体 >RHYTHM_MAX_VARIANTS；
  B 低频稳定族：逐字稳定（变体 ≤RHYTHM_MAX_VARIANTS）且 ≥RHYTHM_MIN_TURNS 轮
     但比 <RHYTHM_ROUND_RATIO；
  C 成束低频：与其他疑似族同轮共现 ≥SUSPECT_BUNDLE_TURNS；
  C2 低覆盖成束（enzyme 兜底层职责并入）：族均覆盖 <MIN_COVERAGE
     且同轮成束——词表读不懂的成束结构。
同族归并（发动机二·cos 同类探测器补装）：族键是字面锚，措辞不同的
同形态变体用 BuiltinSemEncoder 向量 cos≥SEM_FAMILY_COS 归同一族借级。

判定出口（E 闭环）：decide format → 追加 shell_rules_ext.json（路1 外部
规则，organize import 时并入）；noise/content → decided 留痕即终。
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import List

from .organize import (RHYTHM_MAX_VARIANTS, RHYTHM_MIN_TURNS,
                       RHYTHM_ROUND_RATIO, SEM_FAMILY_COS,
                       SUSPECT_BUNDLE_TURNS, EXT_RULES, _head_key, head_pat)

DEFAULT_LIB = Path(__file__).resolve().parent / "suspects_log.json"


def _union_heads(heads: List[str], sem) -> List[List[str]]:
    """发动机二：cos≥阈的族键归同族（union-find，H≈百级 O(H²) 可忽略）。"""
    parent = {h: h for h in heads}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    vec = {h: sem.encode(h) for h in heads}
    for i, a in enumerate(heads):
        for b in heads[i + 1:]:
            from .encoder import cosine
            if cosine(vec[a], vec[b]) >= SEM_FAMILY_COS:
                ra, rb = find(a), find(b)
                if ra != rb:
                    parent[rb] = ra
    groups: dict = defaultdict(list)
    for h in heads:
        groups[find(h)].append(h)
    return list(groups.values())


def collect(rows: List[dict], sem=None) -> List[dict]:
    """从 classify 后的 rows 收疑似结构族（只扫未识别行——
    shell/exec/dup/block 已被路0/1/2 认领，重判即污染分母）。"""
    rows = [r for r in rows
            if r.get("disp") in ("body", "core", "echo", "task",
                                 "directive", "lowcov")]
    turns_all = {r["turn"] for r in rows}
    n = max(1, len(turns_all))
    ht, seen = Counter(), set()
    variants: dict = defaultdict(set)
    sample: dict = {}
    turn_of: dict = defaultdict(set)
    covsum, covn = defaultdict(float), defaultdict(int)
    for r in rows:
        h = _head_key(r["text"])
        key = (r["turn"], h)
        if key not in seen:
            seen.add(key)
            ht[h] += 1
            turn_of[h].add(r["turn"])
        if len(variants[h]) < 5:
            variants[h].add(r["text"][:60])
        sample.setdefault(h, r["text"][:120])
        if sem is not None:
            covsum[h] += sem.coverage(r["text"])
            covn[h] += 1
    # 发动机二：cos 归族（有 sem 才开，无则字面族直通——向后兼容）
    groups = ({tuple([h]) for h in ht} if sem is None
              else {tuple(sorted(g)) for g in _union_heads(list(ht), sem)})
    out = []
    for g in groups:
        lead = max(g, key=lambda h: ht[h])
        turns = set().union(*(turn_of[h] for h in g))
        c = len(turns)
        ratio = c / n
        v = len(set().union(*(variants[h] for h in g)))
        kind = None
        if ratio >= RHYTHM_ROUND_RATIO and v > RHYTHM_MAX_VARIANTS:
            kind = "高频变体"
        elif v <= RHYTHM_MAX_VARIANTS and c >= RHYTHM_MIN_TURNS \
                and ratio < RHYTHM_ROUND_RATIO:
            kind = "低频稳定"
        if not kind:
            continue
        out.append({"head": lead, "kind": kind, "turns": c,
                    "ratio": round(ratio, 2), "variants": v,
                    "members": list(g),
                    "cos_merged": sem is not None and len(g) > 1,
                    "sample": sample[lead], "status": "待判"})
    # C 成束标注（共现≥阈改判"成束低频"）
    heads = {o["head"] for o in out}
    turn_fams = defaultdict(set)
    for r in rows:
        h0 = _head_key(r["text"])
        for o in out:
            if h0 in o["members"]:
                turn_fams[r["turn"]].add(o["head"])
    for o in out:
        bundle = sum(1 for t, fs in turn_fams.items()
                     if o["head"] in fs and len(fs) >= 2)
        o["bundled"] = bundle
        if bundle >= SUSPECT_BUNDLE_TURNS and o["kind"] == "低频稳定":
            o["kind"] = "成束低频"
    # C2 低覆盖成束（enzyme 职责并入：词表读不懂但成束的族）
    if sem is not None:
        low = getattr(sem, "MIN_COVERAGE", 0.3)
        known = {h for o in out for h in o["members"]}
        lowh = {h for h, c in ht.items()
                if h not in known and c >= RHYTHM_MIN_TURNS
                and covsum[h] / max(1, covn[h]) < low}
        tf_low = defaultdict(set)
        for r in rows:
            h0 = _head_key(r["text"])
            if h0 in lowh:
                tf_low[r["turn"]].add(h0)
        for h in lowh:
            bundle = sum(1 for t, fs in tf_low.items()
                         if h in fs and len(fs) >= 2)
            if bundle < 3:
                continue
            out.append({"head": h, "kind": "低覆盖成束", "turns": ht[h],
                        "ratio": round(ht[h] / n, 2),
                        "variants": len(variants[h]), "members": [h],
                        "cos_merged": False, "bundled": bundle,
                        "cov": round(covsum[h] / max(1, covn[h]), 2),
                        "sample": sample[h], "status": "待判"})
    return sorted(out, key=lambda x: -x["turns"])


def save(collected: List[dict], path: Path = None) -> Path:
    """幂等：新族 append；在册族刷新读数（活账不陈旧）；
    decided 在册者永不复活（known 含 decided）。"""
    path = path or DEFAULT_LIB
    data = json.loads(path.read_text(encoding="utf-8")) \
        if path.is_file() else {"suspects": [], "decided": []}
    idx = {s["head"]: s for s in data["suspects"]}
    decided = {s["head"] for s in data.get("decided", [])}
    for s in collected:
        if s["head"] in decided:
            continue
        if s["head"] in idx:
            old = idx[s["head"]]
            for k in ("turns", "ratio", "variants", "sample", "bundled",
                      "members", "cos_merged", "kind"):
                old[k] = s[k]
        else:
            data["suspects"].append(s)
            idx[s["head"]] = s
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    from .changelog import safe_log
    safe_log(str(path), "update", f"隔离区 {len(data['suspects'])} 族",
             "script:suspects")
    return path


def decide(head: str, verdict: str, note: str = "",
           path: Path = None) -> dict:
    """判定出口：format→升格外部壳规则（路1 补员）；noise/content→留痕终。"""
    path = path or DEFAULT_LIB
    data = json.loads(path.read_text(encoding="utf-8"))
    left, moved = [], None
    for s in data["suspects"]:
        if s["head"] == head:
            moved = {**s, "verdict": verdict, "note": note}
            data["decided"].append(moved)
        else:
            left.append(s)
    data["suspects"] = left
    if verdict == "format" and moved:
        ext = json.loads(EXT_RULES.read_text(encoding="utf-8")) \
            if EXT_RULES.is_file() else []
        name = f"sus:{head[:16]}"
        if not any(r.get("name") == name for r in ext):
            ext.append({"name": name, "pat": head_pat(head),
                        "disp": "shell", "blocky": False,
                        "head": head, "from": "suspects:decide",
                        "note": note})
            EXT_RULES.write_text(json.dumps(ext, ensure_ascii=False,
                                            indent=1), encoding="utf-8")
            moved["promoted"] = str(EXT_RULES.name)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    from .changelog import safe_log
    safe_log(str(path), "update", f"判定 {head[:16]}→{verdict}",
             "script:suspects")
    return moved or {"error": f"无此疑似族 {head}"}
