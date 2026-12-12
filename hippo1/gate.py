# -*- coding: utf-8 -*-
"""gate.py —— 验收算法闸：这把尺能不能用（问尺，不问模型）

七问，任一不过即判该尺不可用（宁缺勿滥）。只给证据，不打总分：

  A1 可复现   重算锚向量一致；带冻结指纹必须吻合（换编码器/换源会被抓）
  A2 成梯     投影严格递增 ＋ 相邻 cos 梯度不逆序（只影响档内细分 pos，不影响房间号）
  A3 不撞车   本尺任意两锚 cos < 0.995（同一间房塞了两个人＝房间号不唯一）
  A4 形体     ≥2 档锚、锚非空、刻度档位匹配、radius 合法、role 合法
  A5 自指     每档锚读自己必须落回自己档 —— **房间号自洽**（实证确立）
  A6 正交     本尺的锚句在别把尺上必须读不出（level=None）—— **走廊之间不许串读**
              （旧版就是缺这一条，才让向量互相打架、体系糊成一团）
  A7 尺定位   把本尺的**锚集质心**拿到通用轴上去读，得到"这把尺的意义坐标"。
              设计依据：通用尺子是**给尺子住的、给尺子意义的坐标**"。
              硬判据：**`derived` 尺若在通用轴上读得出坐标 → 拒绝另立**，
              因为那说明这批向量本来就有房子，应当归并；硬造新轴会让无关轴
              越插越多，向量/AI 就会**失去真正方向**，误以为自己属于通用尺下的向量。

A6 需要传入同房子的其他尺；A7 需要传入通用轴集（`axes`）。均只测单向。
"""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence

from .encoder import Encoder, NGramEncoder, cosine
from .read import ladder, read, ruler_coord
from .spec import RulerSpec

CLASH_EPS = 0.995


def accept(spec: RulerSpec, enc: Optional[Encoder] = None,
           others: Sequence[RulerSpec] = (),
           axes: Sequence[RulerSpec] = ()) -> dict:
    e = enc or NGramEncoder()
    checks: Dict[str, dict] = {}

    # ── A4 形体
    problems = spec.validate()
    checks["A4_形体"] = {"pass": not problems, "problems": problems}

    # ── A1 锚可复现（+ 冻结指纹）
    lv = spec.levels()
    ref = spec.anchor_vectors(e)
    same = all(ref[l] == tuple(e.encode(spec.anchors[l])) for l in lv)
    fp_now = spec.fingerprint(e)
    fp_ok = spec.anchor_fp is None or spec.anchor_fp == fp_now
    enc_ok = spec.encoder_fp is None or spec.encoder_fp == e.fp
    checks["A1_可复现"] = {
        "pass": bool(same and fp_ok and enc_ok),
        "deterministic": same, "fingerprint_match": fp_ok,
        "encoder_match": enc_ok, "fingerprint": fp_now, "frozen": spec.anchor_fp,
        "hint": None if (fp_ok and enc_ok) else
        "锚向量与冻结指纹不符——换过编码器/向量源/锚句，旧读数已作废",
    }

    # ── A2 成梯
    lad = ladder(spec, e)
    violations: List[str] = []
    if lad is None:
        checks["A2_成梯"] = {"pass": False, "violations": ["极轴退化（两极锚重合）"]}
    else:
        apos = lad["anchor_pos"]
        for i in range(len(apos) - 1):
            if apos[i] >= apos[i + 1]:
                violations.append(
                    f"{lv[i]}->{lv[i + 1]} 投影逆序 {apos[i]:+.4f}->{apos[i + 1]:+.4f}")
        adj = [cosine(ref[lv[i]], ref[lv[i + 1]]) for i in range(len(lv) - 1)]
        skip = [cosine(ref[lv[i]], ref[lv[i + 2]]) for i in range(len(lv) - 2)]
        for i, s in enumerate(skip):
            if s > adj[i]:
                violations.append(
                    f"cos 梯度逆序：{lv[i]}~{lv[i + 2]}={s:.4f} > "
                    f"{lv[i]}~{lv[i + 1]}={adj[i]:.4f}")
        checks["A2_成梯"] = {
            "pass": not violations, "violations": violations,
            "anchor_pos": [round(x, 4) for x in apos],
            "adjacent_cos": [round(x, 4) for x in adj],
            "skip_cos": [round(x, 4) for x in skip],
            "consequence": "阶梯不平 ⇒ 档内细分 pos 拒发（**房间号 level 不受影响**）",
        }

    # ── A3 不撞车（尺内）
    clashes = []
    for i in range(len(lv)):
        for j in range(i + 1, len(lv)):
            c = cosine(ref[lv[i]], ref[lv[j]])
            if c >= CLASH_EPS:
                clashes.append({"pair": [lv[i], lv[j]], "cos": round(c, 4)})
    checks["A3_不撞车"] = {"pass": not clashes, "clashes": clashes,
                           "threshold": CLASH_EPS}

    # ── A5 自指（房间号自洽）
    misses = []
    for l in lv:
        r = read(spec.anchors[l], spec, e)
        if r["level"] != l:
            misses.append({"anchor_level": l, "read_back": r["level"],
                           "nearest": r["nearest"], "cos": r["cos"],
                           "why": r["reasons"]["level"] or "misrouted"})
    checks["A5_自指"] = {
        "pass": not misses, "misses": misses,
        "meaning": "把锚放进自己房间，必须读回同一房间号；读不回＝房间号不唯一/门太窄",
    }

    # ── A6 正交（走廊之间不串读）
    leaks: List[dict] = []
    if others:
        for other in others:
            if other.id == spec.id:
                continue
            for l in lv:
                r = read(spec.anchors[l], other, e)
                if r["level"] is not None:
                    leaks.append({"my_anchor": l, "leaked_into": other.id,
                                  "their_level": r["level"], "cos": r["cos"]})
    checks["A6_正交"] = {
        "pass": not leaks, "leaks": leaks, "checked_against": [o.id for o in others
                                                               if o.id != spec.id],
        "meaning": "本走廊的锚句在别的走廊上也读得出房间号 = 两条走廊重叠，坐标不再正交",
        "note": "未传 others 时本项视为未检（pass=True 只在有空列表时成立）",
    }

    # ── A7 尺定位（通用轴＝给尺子住的坐标系；衍生尺不许在里面有坐标）
    rc = ruler_coord(spec, axes, e) if axes else {}
    hits = {k: {"centroid": v["centroid_level"], "anchors": v["anchor_hits"]}
            for k, v in rc.items() if v["in_system"]}
    if not axes:
        checks["A7_尺定位"] = {
            "pass": True, "skipped": True, "ruler_coord": {},
            "meaning": "未传通用轴集 axes，本项视为未检",
        }
    elif spec.role == "derived":
        checks["A7_尺定位"] = {
            "pass": not hits, "ruler_coord": rc, "hits": hits,
            "meaning": "衍生尺若在通用轴上读得出坐标 ⇒ 这批向量本来就有房子，"
                       "应当归并而不是另立新轴；硬造只会让无关轴污染 xyz 体系，"
                       "使向量/AI 失去真正方向",
        }
    else:
        checks["A7_尺定位"] = {
            "pass": True, "ruler_coord": rc, "hits": hits,
            "meaning": "axis/domain 尺在通用体系里的『意义坐标』（仅记录，不判定）",
        }

    ok = all(c["pass"] for c in checks.values())
    for k in ("A5_自指", "A6_正交"):
        if k == "A6_正交" and not others:
            checks[k]["skipped"] = True
            ok = all(c["pass"] for n, c in checks.items() if n != k)
    return {"ok": ok, "spec": spec.id, "name": spec.name,
            "coord_id": {"encoder": e.fp, "anchor": fp_now,
                         "origin": f"{spec.origin_mode()}:{spec.origin_fp(e)}"},
            "checks": checks,
            "usable": {"level": checks["A5_自指"]["pass"] and checks["A1_可复现"]["pass"],
                       "pos": bool(lad and lad["monotonic"]
                                   and checks["A1_可复现"]["pass"])},
            "summary": {"total": len(checks),
                        "passed": sum(1 for c in checks.values() if c["pass"])}}
