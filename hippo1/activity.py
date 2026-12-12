# -*- coding: utf-8 -*-
r"""activity.py —— 活动层：推理 / 熔炼 / 尺间信息组织

设计方 2026-12-08 定调：

  "之前旧海马体那些打架现在也可以用了，这些其实都是属于**活动部分**
    （推理，熔炼，尺子之间信息组织等等，类似于其他海马体功能），
    毕竟整理好了也不用担心再次打架。"

**病根诊断（复核后确认）**：旧版那些机制本身不是错的——跨尺余量、cos 排序、
投影插值、frame 白化、共变聚类、梦式熔炼，都是**活动**（对已整理好的坐标做加工）。
旧版把它们放进了**坐标层**，让活动结果反过来决定"这条记忆属于哪个房间"，
于是尺子互相投票、向量打架。**分层之后它们全部合法**：

  ┌ 坐标层（结构·静态·已冻结）──────────────────────────────┐
  │ 房间号 level 只由 `distance(sin) <= radius` 一刀切决定      │
  │ 18 把通用轴两两正交、origin 冻结、frame 隔离、注册制        │
  └──────────────────────────────────────────────┘
                    ↑ 只读，永不写回
  ┌ 活动层（功能·动态·本模块）──────────────────────────────┐
  │ relate  尺间信息组织（共变/正交矩阵，可用 cos 与相关系数）  │
  │ infer   推理（把落位组合读成结论，缺的尺明说"不知道"）      │
  │ smelt   熔炼（同房间多条 → 新锚候选，梦/睡眠式固化）        │
  └──────────────────────────────────────────────┘

**硬隔离纪律（L11）**：活动层可以用 cos、可以排序、可以聚类、可以算余量——
但**产物一律是"候选/结论"，不许写回坐标层**。本模块刻意**不 import**
`registry` / `store` 的任何写接口，函数只吃数据、只吐数据；
熔炼出的新锚要生效，必须另走人工 `register` + `freeze`（换坐标系＝换身份）。

旧件对应表（早期原型与上一代开源实现均只读，可按需 import 复用）：

| 活动 | 早期原型旧件 | 开源版旧件 |
|---|---|---|
| 尺间信息组织 | `jiajia_hippo_covary.py`、`jiajia_universal_ruler_graph.py` | `organizer.py`、`spaces.py` |
| 推理 | `jiajia_hippo_ask.py`、`jiajia_principle_isomorph.py`、`jiajia_hippo_five_gate.py` | — |
| 熔炼 | `jiajia_hippo_dream*.py`、`jiajia_hippocampus_sleep100.py` | `evolve.py` |
| 向量治理 | `jiajia_frame_test.py`、`jiajia_hippo_vector_census.py` | `frame.py`、`vecsource.py` |
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence

from .encoder import Encoder, NGramEncoder, cosine
from .read import project

COVARY_R = 0.5      # |r| ≥ 0.5 判共变（同原理簇候选）——沿用造尺共变法判据
ORTHOGONAL_R = 0.2  # |r| < 0.2 判正交（互补维度，坐标系合法性证据）


def _pearson(xs: Sequence[float], ys: Sequence[float]) -> Optional[float]:
    n = len(xs)
    if n < 3:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    if sx <= 1e-12 or sy <= 1e-12:
        return None
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy)


def relate(specs: Sequence, corpus: Sequence[str],
           enc: Optional[Encoder] = None) -> dict:
    """**尺间信息组织**：多把尺同量一批语料，看读数是否线性共变。

    判据沿用造尺共变法：`|r| ≥ 0.5` → 共变（同原理簇，合并/命名候选）；
    `|r| < 0.2` → 正交（互补维度，坐标系合法性的证据）；其间为弱相关。
    **这是活动，不是坐标**：结果只用于"该不该把两把尺归成一个原理簇"，
    绝不改动任何尺的房间号。
    """
    e = enc or NGramEncoder()
    vecs = [e.encode(t) for t in corpus]
    cols: Dict[str, List[float]] = {}
    for sp in specs:
        vals = []
        for v in vecs:
            p = project(v, sp, e)
            vals.append(float(p) if p is not None else float("nan"))
        cols[sp.id] = vals

    pairs = []
    ids = [sp.id for sp in specs]
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            a, b = ids[i], ids[j]
            xs, ys = cols[a], cols[b]
            clean = [(x, y) for x, y in zip(xs, ys)
                     if not (math.isnan(x) or math.isnan(y))]
            r = _pearson([c[0] for c in clean], [c[1] for c in clean])
            verdict = ("样本不足" if r is None else
                       "共变" if abs(r) >= COVARY_R else
                       "正交" if abs(r) < ORTHOGONAL_R else "弱相关")
            pairs.append({"pair": [a, b], "r": (round(r, 4) if r is not None else None),
                          "n": len(clean), "verdict": verdict})
    return {"activity": "relate", "corpus": len(corpus), "rulers": ids,
            "pairs": pairs,
            "summary": {v: sum(1 for p in pairs if p["verdict"] == v)
                        for v in ("共变", "正交", "弱相关", "样本不足")},
            "writable": False,
            "note": "共变簇只是**合并/命名候选**，要落地须人工 register+freeze；"
                    "本活动不改任何房间号"}


def infer(rec: dict, labels: Optional[Dict[str, str]] = None) -> dict:
    """**推理**：把一条记忆的落位组合读成结论。

    纪律：推理**只用已落位的房间号**（坐标层的结论），
    **不重新算相似度去补位**——缺的尺就明说"不知道"，不猜。
    """
    labels = labels or {}
    hits = {}
    for sid, lvl in {**(rec.get("room") or {}), **(rec.get("rooms") or {})}.items():
        if lvl is not None:
            hits[labels.get(sid, sid)] = lvl
    known = list(hits)
    unknown = [labels.get(sid, sid)
               for sid, lvl in {**(rec.get("room") or {}),
                                **(rec.get("rooms") or {})}.items()
               if lvl is None]
    if not hits:
        conclusion = "无落位：坐标层给不出结论，应交造房子流程（不硬塞、不猜）"
    elif len(hits) == 1:
        conclusion = f"单维落位：{known[0]} 第{hits[known[0]]}档"
    else:
        conclusion = ("多维落位：" + "、".join(f"{k} 第{v}档" for k, v in hits.items())
                      + " ⇒ 可做共变推理（见 relate）")
    return {"activity": "infer", "text": (rec.get("text") or "")[:40],
            "落位": hits, "不知道": unknown, "结论": conclusion,
            "writable": False}


def smelt(records: Sequence[dict], min_support: int = 2,
          enc: Optional[Encoder] = None) -> dict:
    """**熔炼**：同一房间里的多条记忆，熔成一条更高层的**新锚候选**。

    对应旧件梦/睡眠式固化（`jiajia_hippo_dream*.py`、`sleep100`、`evolve.py`）。
    纪律：产物是**候选**，不是标准向量。要成为锚必须人工 `register` + `freeze`
    ——因为换锚＝换坐标系，旧房间号会全部作废，机器不许自行决定。
    """
    e = enc or NGramEncoder()
    groups: Dict[str, List[dict]] = {}
    for r in records:
        key = r.get("room_short") or "-"
        if key == "-":
            continue                      # 无落位的不参与熔炼（没有共同房间，熔不出东西）
        groups.setdefault(key, []).append(r)

    candidates = []
    for room, members in sorted(groups.items()):
        if len(members) < min_support:
            continue
        vecs = [e.encode(m["text"]) for m in members]
        dim = len(vecs[0])
        ctr = [sum(v[d] for v in vecs) / len(vecs) for d in range(dim)]
        # 取离质心最近的那条当候选锚（最有代表性，不是最极端）
        best = min(range(len(members)), key=lambda i: -cosine(vecs[i], ctr))
        candidates.append({
            "room": room, "support": len(members),
            "candidate_anchor": members[best]["text"],
            "members": [m["text"] for m in members],
            "sources": [m.get("source") for m in members if m.get("source")],
        })
    return {"activity": "smelt", "rooms": len(groups),
            "candidates": candidates,
            "skipped_no_room": sum(1 for r in records
                                   if not (r.get("room_short") or "-") != "-"),
            "min_support": min_support, "writable": False,
            "note": "熔炼产物是**新锚候选**；要生效必须人工 register + freeze"
                    "（换锚＝换坐标系，旧房间号一律作废）"}


def preplay(placements, records=None):
    """**T4 清醒前测重放（preplay 规划）**：行动前预演候选会撞上什么。

    生物依据：清醒海马正向预演未走过的轨迹，决策前"先跑一遍"。
    输入 `placements`＝候选的**已落位结果**（由应用层跑 address 后传入——
    活动层自身不碰 store，隔离闸不破）；`records`＝旧账的落位记录。
    输出每个候选：住哪些房间、和哪些旧账同房（同房＝落地会撞上既有历史）。
    只预演一步（一步预判铁律）；产物是候选与结论，writable=False（L11）。
    """
    out = []
    for p in placements:
        rooms = {k: v for k, v in {**p.get("room", {}),
                                   **p.get("rooms", {})}.items()
                 if v is not None}
        neighbors = []
        for r in (records or []):
            rr = {k: v for k, v in {**r.get("room", {}),
                                    **r.get("rooms", {})}.items()
                  if v is not None}
            shared = [f"{k}:{v}" for k, v in rr.items()
                      if rooms.get(k) == v and k in rooms]
            if shared:
                neighbors.append({"text": (r.get("text") or "")[:40],
                                  "shared_rooms": shared})
        out.append({"candidate": (p.get("text") or "")[:60],
                    "rooms": rooms,
                    "collides_with": neighbors[:5],
                    "verdict": ("⚠ 会进已有历史的房间（落地将撞上列出的条目）"
                                if neighbors else
                                "○ 落位房间暂无旧账——新地盘" if rooms else
                                "? 测不出——预演不给假安心")})
    return {"activity": "preplay", "trials": out, "writable": False,
            "note": "只预演一步；冲突是提示不是否决——决定权在调用方与设计方"}


def propose(records_dir, ruler_id="P_GUOFENG", min_level=4):
    """**海马体 → 系统的输出通道**：从成功台账直接吐出可跑的绘画方案。

    设计依据：应该是海马体给你提示词，你直接跑就行。海马体正常就应该自动把
    成功的绘画提示词或者脚本输出给系统；脚本能用就直接用，不行改好再跑。
    不是测系统的绘画能力。"

    所以创意不靠调用方现场想——**成功的经验就是提示词的真源**。
    台账（vector_records\\*_coord.json）逐张记着：图、双语轨提示词、尺定档、
    参数、执行脚本。本函数只读台账、只吐方案，不写任何东西（L11 纪律不变）。
    """
    import json as _json
    from pathlib import Path as _P
    cands, skipped = [], []
    for p in sorted(_P(str(records_dir)).glob("*_coord.json")):
        try:
            d = _json.loads(p.read_text(encoding="utf-8"))
        except (ValueError, OSError) as e:
            # 云端审计：宽口 except 把真故障伪装成"无记录"——收窄并留痕
            skipped.append({"file": p.name, "why": f"台账读不开: {type(e).__name__}"})
            continue
        hippo = d.get("hippo") or {}
        if ruler_id and ruler_id not in str(hippo.get("ruler", "")):
            continue                     # 别域的台账不掺和（审计：ruler_id 原本不参与过滤）
        lvl = hippo.get("level")
        if isinstance(lvl, str):         # 审计：字符串档位在比较处 TypeError
            try:
                lvl = int(lvl)
            except ValueError:
                skipped.append({"file": p.name, "why": f"level 非法: {lvl!r}"})
                continue
        img = d.get("image")
        if lvl is None or not img or not _P(str(img)).exists():
            continue
        if not d.get("measured_zh"):
            # 没有图测的记录＝文本自夸档，不许 launder 成经验
            skipped.append({"file": p.name, "why": "无图对尺记录，不收为经验"})
            continue
        cands.append((lvl, d.get("ts") or "", d, p))
    if not cands:
        return {"ready": False, "ruler": ruler_id,
                "skipped": skipped,
                "reason": f"台账里还没有第{min_level}档以上的**图对尺**成功记录——"
                          "本轮按新探索跑；跑完自动回填图对尺台账，下次海马体才吐得出"}
    cands.sort(key=lambda x: (x[0], x[1]), reverse=True)
    lvl, ts, d, p = cands[0]
    if lvl < min_level:
        return {"ready": False, "ruler": ruler_id,
                "reason": f"最好一档只有 {lvl}（低于基准 {min_level}）：{p.name}——"
                          "海马体不代拍板，交回人工定夺"}
    script = d.get("script") or "07_绘画域应用\\submit_guofeng.py"
    return {"ready": True, "ruler": ruler_id, "level": lvl, "source": str(p),
            "skipped": skipped,
            "prompt_en": d.get("prompt_en"), "prompt_zh": d.get("prompt_zh_claim"),
            "params": d.get("params") or {"cfg": 4.5, "steps": 28,
                                          "width": 832, "height": 1216,
                                          "sampler": "dpmpp_2m",
                                          "scheduler": "karras",
                                          "_note": "台账未存参数，用启动基线默认"},
            "script": script,
            "script_exists": _P(str(script)).is_file(),
            "seed_reuse": d.get("seed"),
            "how": "脚本能用→直接跑；报错→维护者改脚本再跑（不改海马体给的正向词）"}
