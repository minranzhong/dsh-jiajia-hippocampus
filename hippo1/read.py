# -*- coding: utf-8 -*-
"""read.py —— 读数：报房间号 + 看人在不在（最小逻辑单元）

设计方的定位（2026-12-08）：海马体是**大房子**——
  房子＝尺系，走廊＝一把尺，房间＝一个档位，人＝一条记忆。
  找记忆：**先看房间号，再看到人在不在**。

由此定死三条，不再有第二种表达：
  1. `level` = 房间号。**唯一权威坐标**，离散、互斥。有就是有，没有就是 None。
  2. `pos`   = 档内细分（第 3.6 档）的附加信息，**不参与判定房间号**，
               阶梯不平就拒发——但不影响"他在哪个房间"这个结论。
  3. 证据    = `cos`（在不在的强度）＋ `distance`(=sin) ＋ `theta_deg`（离多远）。
               永远发，不吃原点/极轴/插值。

旧版的病是**同一个事实被两处编码**（`slot` 有值 + `gate=void` + `status`），
于是自相矛盾。这里一个事实只在一个字段上说话：
  房间号 = `level`；为什么没有 = `reasons["level"]`；细分 = `pos`（可空）。
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence

from .encoder import Encoder, NGramEncoder
from .encoder_router import encoder_for
from .spec import COS45, COS_BLUR, RulerSpec, nearest


def ladder(spec: RulerSpec, enc: Optional[Encoder] = None) -> Optional[dict]:
    """投影阶梯：极轴 + 原点 → 每档锚在轴上的位置 + 用户刻度。"""
    e = encoder_for(enc, spec)
    ax = spec.axis(e)
    ctr = spec.center(e)
    if ax is None or ctr is None:
        return None
    if len(ctr) != len(ax):
        raise ValueError(f"origin dim {len(ctr)} != 读数空间 dim {len(ax)}")
    ref = spec.anchor_vectors(e)
    scale = spec.scale()
    lv = spec.levels()
    apos = [sum((ref[l][d] - ctr[d]) * ax[d] for d in range(len(ax))) for l in lv]
    monotonic = all(apos[i] < apos[i + 1] for i in range(len(apos) - 1))
    return {"levels": lv, "anchor_pos": apos,
            "ticks": [scale[l] for l in lv],
            "axis": ax, "center": ctr, "monotonic": monotonic}


def project(vec: Sequence[float], spec: RulerSpec,
            enc: Optional[Encoder] = None) -> Optional[float]:
    e = encoder_for(enc, spec)
    ax = spec.axis(e)
    ctr = spec.center(e)
    if ax is None or ctr is None:
        return None
    return sum((vec[d] - ctr[d]) * ax[d] for d in range(len(ax)))


def coord_id(spec: RulerSpec, enc: Optional[Encoder] = None) -> Dict[str, str]:
    """坐标系身份证：两条读数可比 ⇔ 这四项全同。"""
    e = encoder_for(enc, spec)
    return {"encoder": e.fp, "anchor": spec.fingerprint(e),
            "origin": f"{spec.origin_mode()}:{spec.origin_fp(e)}", "spec": spec.id}


def read_vec(vec: Sequence[float], spec: RulerSpec,
             enc: Optional[Encoder] = None, label: str = "") -> dict:
    """一个**向量**在某把尺上的读数：房间号 + 在不在的证据。

    与 `read()` 完全同口径，区别只在入口吃向量而不是文本。
    存在的理由（实证确立）："通用尺子是**给尺子住的、给尺子意义的坐标**"——
    要给一把尺定位，得拿它的**锚集质心**去读通用轴，而不是拿某一句话去读。
    """
    e = encoder_for(enc, spec)
    out: dict = {
        "spec": spec.id, "coord_id": coord_id(spec, e), "text": label[:40],
        "level": None, "pos": None, "nearest": None,
        "cos": 0.0, "distance": 1.0, "theta_deg": 90.0, "tan": None,
        "band": "out", "radius": round(spec.radius, 4), "in_radius": False,
        "origin_mode": spec.origin_mode(),
        "reasons": {"level": None, "pos": None},
    }
    if math.sqrt(sum(x * x for x in vec)) <= 1e-12:
        out["reasons"] = {"level": "zero-vector", "pos": "zero-vector"}
        return out

    lvl, c, dist = nearest(spec, vec, e)
    theta = math.degrees(math.acos(max(-1.0, min(1.0, c))))
    # 距离判定只走 sin 通道（实证确立）：cos 不进判定，只作方向记录
    in_radius = dist <= spec.radius
    out.update({
        "nearest": lvl, "cos": round(c, 4), "theta_deg": round(theta, 3),
        "distance": round(dist, 4), "in_radius": bool(in_radius),
        "tan": round(dist / c, 4) if c > 1e-9 else None,
        "band": ("out" if c < COS45 - COS_BLUR
                 else "border" if c < COS45 + COS_BLUR else "in"),
    })

    # ── 房间号：距离在吸附半径内才给（唯一权威坐标，一刀切无灰度）
    if in_radius:
        out["level"] = lvl
    else:
        out["reasons"]["level"] = "outside-radius"

    # ── 档内细分：过门 + 阶梯单调才给；给不出不影响房间号
    if out["level"] is None:
        out["reasons"]["pos"] = "outside-radius"
        return out
    lad = ladder(spec, e)
    if lad is None:
        out["reasons"]["pos"] = "degenerate-axis"
        return out
    if not lad["monotonic"]:
        out["reasons"]["pos"] = "ladder-nonmonotonic"
        return out
    p = project(vec, spec, e)
    pts = list(zip(lad["anchor_pos"], lad["ticks"]))
    if p is None:
        out["reasons"]["pos"] = "degenerate-axis"
    elif p <= pts[0][0]:
        out["pos"] = round(pts[0][1], 3)
    elif p >= pts[-1][0]:
        out["pos"] = round(pts[-1][1], 3)
    else:
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            if x0 <= p <= x1:
                out["pos"] = round(y0 + (p - x0) / ((x1 - x0) or 1e-9) * (y1 - y0), 3)
                break
    return out


def read(text: str, spec: RulerSpec, enc: Optional[Encoder] = None) -> dict:
    """一条记忆（文本）在某把尺上的读数：房间号 + 在不在的证据。"""
    e = encoder_for(enc, spec)
    # 覆盖率闸（S1）：编码器自报认识度低时拒发读数——
    # "引擎看不懂这句"与"这句离锚远"是两种孤儿，不许混谈（L5 补全形态）。
    cov = getattr(e, "coverage", None)
    if cov is not None:
        c = cov(text)
        min_cov = getattr(e, "MIN_COVERAGE", 0.3)
        if c < min_cov:
            # 返回契约必须与 read_vec 同键集（2026-12-10 实测抓真 bug：
            # 精简返回使 store.address/read_rooms 取 nearest 时 KeyError——
            # 低覆盖孤儿语义留在 reasons，接口键一个不许少）
            return {"spec": spec.id, "coord_id": coord_id(spec, e),
                    "text": text[:40],
                    "level": None, "pos": None, "nearest": None,
                    "cos": 0.0, "distance": 1.0, "theta_deg": 90.0,
                    "tan": None, "band": "out",
                    "radius": round(spec.radius, 4), "in_radius": False,
                    "origin_mode": spec.origin_mode(),
                    "coverage": round(c, 3),
                    "reasons": {"level": f"low-coverage({c:.2f}<{min_cov})",
                                "pos": "low-coverage"}}
    return read_vec(e.encode(text), spec, e, label=text)


def ruler_coord(spec: RulerSpec, axes: Sequence[RulerSpec],
                enc: Optional[Encoder] = None) -> Dict[str, dict]:
    """**一把尺在通用轴体系里的坐标**＝这把尺的"意义坐标"。

    设计方 2026-12-08："那是给尺子住的，是给尺子意义的坐标"。
    双判据（字面编码器下质心常读不出，只看质心会漏判）：
      · `centroid_level` 锚集质心在轴上的档位
      · `anchor_levels`  本尺**每档锚句**在轴上的档位（与 A6 同机制）
      · `in_system`      任一非空 ⇒ 这把尺在通用体系里**有位置**

    全空 ＝ 这把尺不在通用体系内（正交的新维度／衍生尺就应当如此）。
    """
    e = enc or NGramEncoder()
    ref = spec.anchor_vectors(e)
    lv = spec.levels()
    ctr = None
    if lv:
        dim = len(ref[lv[0]])
        ctr = [sum(ref[l][d] for l in lv) / len(lv) for d in range(dim)]
    out: Dict[str, dict] = {}
    for ax in axes:
        anchor_levels = {
            l: read_vec(ref[l], ax, e, label=f"<anchor:{spec.id}:{l}>")["level"]
            for l in lv
        }
        centroid_level = (read_vec(ctr, ax, e, label=f"<ruler:{spec.id}>")["level"]
                          if ctr is not None else None)
        hits = {l: v for l, v in anchor_levels.items() if v is not None}
        out[ax.id] = {"centroid_level": centroid_level,
                      "anchor_levels": anchor_levels, "anchor_hits": hits,
                      "in_system": bool(hits) or centroid_level is not None}
    return out


def read_rooms(text: str, specs: Sequence[RulerSpec],
               enc: Optional[Encoder] = None) -> dict:
    """**报房间号**：每把尺各报各的，正交并存，**不竞选、不排序、不仲裁**。"""
    rooms: Dict[str, Optional[int]] = {}
    evidence: Dict[str, dict] = {}
    for sp in specs:
        r = read(text, sp, encoder_for(enc, sp))
        rooms[sp.id] = r["level"]
        evidence[sp.id] = {
            "level": r["level"], "nearest": r["nearest"], "pos": r["pos"],
            "cos": r["cos"], "distance": r["distance"], "theta_deg": r["theta_deg"],
            "band": r["band"],
            "reasons": {k: v for k, v in r["reasons"].items() if v},
        }
    return {"text": text[:40], "rooms": rooms, "evidence": evidence,
            "housed": any(v is not None for v in rooms.values())}


def read_many(texts: Sequence[str], spec: RulerSpec,
              enc: Optional[Encoder] = None) -> List[dict]:
    return [read(t, spec, enc) for t in texts]


def invariant_report(text: str, enc: Optional[Encoder] = None) -> dict:
    """语言层自检（内核自带，不用另开命令）。"""
    from .encoder import invariance
    e = enc or NGramEncoder()
    inv = invariance(text, e)
    bad = {k: v for k, v in inv.items() if v < 0.999999}
    return {"ok": not bad, "invariants": inv, "violations": bad,
            "unsupported": ["同义改写", "繁简差异", "语序变化"],
            "note": "后三项是字符 n-gram 的语言层上限，要硬坐标必须换语义编码器"}
