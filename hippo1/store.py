# -*- coding: utf-8 -*-
"""store.py —— 上架：先建容器坐标，再暴力遍历吸附（**全程不用软归属**）

设计依据顺序，不可颠倒：

  ① **建大房间（容器 · 绝对坐标）**：几把 `role="axis"` 的通用尺（像 xyz）各报一档，
     组成 `room` ＝ 这条记忆的绝对坐标（房间号）。
     通用轴是**给尺子住的、给尺子意义的坐标**（`gate.ruler_coord` 就是拿它给尺定位），
     由人钦定且冻结，**不许被自动扩张**。
  ② **暴力遍历吸附（整理）**：所有 `role="domain"` 的专用尺逐个遍历，
     每把尺找出最近锚（标准向量），**距离在半径内就吸附**，超出就明确不吸附。
     海马体就是"简单暴力遍历切分逻辑单元 → 吸附"——不排序、不投票、不判 top1。

**frame 隔离（v1.5.0，设计方 12-08 第四段纠正）**：
`role="derived"` 的局部尺（为孤儿另造的新房子）**不许进 root**；
`role="axis"` 的通用轴也**不许进子房子**。
因为非通用房间下的向量坐标**只能是那把尺自己给的绝对坐标**——一旦混进通用 xyz 体系，
将来多次累积的无关轴会让向量／AI **失去真正方向**，误以为自己属于通用尺下的向量。
混用一律 `raise`，不静默容忍。

**一刀切纪律**：吸附判定只有一条 `distance(=sin) <= radius`。
没有 margin、没有 pending、没有"两条走廊都像算谁的"。距离超半径就是不在这个房间，
没有灰色地带——否则逻辑单元会飘到别的房间。

物理源纪律：条目可带 `source`（绝对路径:行号）。语义坐标会随锚/编码器漂移，出处不会。
"""
from __future__ import annotations

from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from .encoder import Encoder, NGramEncoder
from .encoder_router import encoder_for
from .read import read
from .spec import RulerSpec, SpecError

ROOT_FRAME = "root"


def _as_item(raw) -> dict:
    if isinstance(raw, dict):
        return {"text": str(raw.get("text", "")), "source": raw.get("source")}
    return {"text": str(raw), "source": None}


def split_roles(specs: Sequence[RulerSpec]
                ) -> Tuple[List[RulerSpec], List[RulerSpec], List[RulerSpec]]:
    """拆成（通用轴尺 axis, 专用域尺 domain, 局部衍生尺 derived）。"""
    return ([sp for sp in specs if sp.role == "axis"],
            [sp for sp in specs if sp.role == "domain"],
            [sp for sp in specs if sp.role == "derived"])


def coord_givers(specs: Sequence[RulerSpec], frame: str = ROOT_FRAME
                 ) -> Tuple[List[RulerSpec], List[RulerSpec], str]:
    """按 frame 决定"谁给绝对坐标"，并拦住跨体系混用（返回 坐标尺, 域尺, 坐标标签）。"""
    axes, doms, derived = split_roles(specs)
    if len(axes) + len(doms) + len(derived) != len(list(specs)):
        raise SpecError("存在未知 role 的尺（应 axis|domain|derived）")
    if frame == ROOT_FRAME:
        if derived:
            raise SpecError(
                f"通用坐标系(root)里不许混入衍生尺 {[d.id for d in derived]}："
                "局部坐标会冒充绝对坐标，无关轴累积会让向量失去真正方向")
        return axes, doms, "axis"
    if axes:
        raise SpecError(
            f"子房子 {frame} 里不许混入通用轴 {[a.id for a in axes]}："
            "通用轴是给尺子住的固定坐标系，不许被自动扩张")
    if not derived:
        raise SpecError(f"子房子 {frame} 没有衍生尺，无从给局部绝对坐标")
    return derived, doms, "derived"


def room_key(room: Dict[str, Optional[int]]) -> str:
    """把绝对坐标压成可查的房间键：'A1:3|A2:5'；缺轴用 'A1:-'。"""
    if not room:
        return "-"
    return "|".join(f"{k}:{('-' if v is None else v)}" for k, v in room.items())


def room_short(room: Dict[str, Optional[int]]) -> str:
    """只列出**命中**的轴（给人看的紧凑视图）。

    10 根轴时 `room_key` 会是 `L1:-|L2:-|…|T6:3` 这种长串——它是规范形式、不能改，
    但人要看的是"这条记忆到底落在哪几根轴上"，所以另给一个短视图。
    """
    hit = {k: v for k, v in room.items() if v is not None}
    return room_key(hit) if hit else "-"


def address(items: Iterable, specs: Sequence[RulerSpec],
            enc: Optional[Encoder] = None, frame: str = ROOT_FRAME) -> dict:
    """给每条记忆：建容器坐标 + 暴力遍历吸附到各专用尺的房间。

    `frame="root"` 用通用轴给绝对坐标；`frame=<房子号>` 用该房子的衍生尺给局部绝对坐标。
    """
    givers, doms, coord_label = coord_givers(specs, frame)
    used_enc = {}

    def _enc_for(sp):
        es = encoder_for(enc, sp)
        used_enc[sp.id] = getattr(es, "fp", "?")
        return es

    records: List[dict] = []
    per_spec: Dict[str, int] = {sp.id: 0 for sp in doms}
    per_room: Dict[str, int] = {}
    empty = 0

    for raw in items:
        item = _as_item(raw)
        if not item["text"].strip():
            empty += 1
            continue

        # ① 容器：坐标尺（root=通用轴 / 子房子=衍生尺）给绝对坐标
        room: Dict[str, Optional[int]] = {}
        room_ev: Dict[str, dict] = {}
        for sp in givers:
            r = read(item["text"], sp, _enc_for(sp))
            room[sp.id] = r["level"]
            room_ev[sp.id] = {"level": r["level"], "nearest": r["nearest"],
                              "distance": r["distance"], "radius": r["radius"],
                              "cos": r["cos"]}
        key = room_key(room)
        per_room[key] = per_room.get(key, 0) + 1

        # ② 遍历吸附：专用尺逐个遍历，距离在半径内即吸附
        #    设计依据：通用尺子还是要有标准向量（理解为这个地方有房子），
        #    不然怎么吸附啊"——标准向量所在即房子，读到就是入住，不设"过道"态。
        rooms: Dict[str, Optional[int]] = {}
        evidence: Dict[str, dict] = {}
        for sp in doms:
            r = read(item["text"], sp, _enc_for(sp))
            rooms[sp.id] = r["level"]
            if r["level"] is not None:
                per_spec[sp.id] += 1
            evidence[sp.id] = {
                "level": r["level"], "nearest": r["nearest"], "pos": r["pos"],
                "cos": r["cos"], "distance": r["distance"], "radius": r["radius"],
                "in_radius": r["in_radius"], "theta_deg": r["theta_deg"],
                "band": r["band"],
                "reasons": {k: v for k, v in r["reasons"].items() if v},
            }

        absorbed_coord = any(v is not None for v in room.values())
        absorbed_domain = any(v is not None for v in rooms.values())
        absorbed = absorbed_coord or absorbed_domain
        parts = ([coord_label] if absorbed_coord else []) + \
                (["domain"] if absorbed_domain else [])
        records.append({
            **item, "frame": frame, "room": room, "room_key": key,
            "room_short": room_short(room),
            "room_evidence": room_ev, "rooms": rooms, "evidence": evidence,
            "absorbed": absorbed, "housed_by": "+".join(parts) or None,
        })

    absorbed_n = sum(1 for r in records if r["absorbed"])
    by_coord = sum(1 for r in records
                   if any(v is not None for v in r["room"].values()))
    by_domain = sum(1 for r in records
                    if any(v is not None for v in r["rooms"].values()))
    # 每把尺的坐标身份按它自己的磁头记；全部同宇宙时保留单值 encoder 字段。
    uniq = sorted({v for v in used_enc.values() if v != "?"})
    primary_enc = used_enc.get(givers[0].id) if givers else (
        used_enc.get(specs[0].id) if specs else "?")
    coord_ids = []
    for sp in specs:
        es = encoder_for(enc, sp)
        coord_ids.append({"spec": sp.id, "role": sp.role,
                          "encoder": getattr(es, "fp", "?"),
                          "anchor": sp.fingerprint(es),
                          "origin": f"{sp.origin_mode()}:{sp.origin_fp(es)}",
                          "radius": round(sp.radius, 4)})
    return {
        "records": records,
        "summary": {"total": len(records), "absorbed": absorbed_n,
                    "unabsorbed": len(records) - absorbed_n, "empty": empty,
                    "frame": frame, "coord_label": coord_label,
                    "housed_by_coord": by_coord, "housed_by_domain": by_domain,
                    "housed_by_axis": by_coord if coord_label == "axis" else 0,
                    "per_spec": per_spec, "per_room": per_room,
                    "coord_givers": [sp.id for sp in givers],
                    "axes": [sp.id for sp in givers if sp.role == "axis"],
                    "domains": [sp.id for sp in doms]},
        "coord_id": {"encoder": primary_enc if len(uniq) <= 1 else "mixed",
                     "frame": frame,
                     "encoders_by_spec": used_enc,
                     "specs": coord_ids},
    }


def lookup(records: Sequence[dict], spec_id: str, level: int) -> List[dict]:
    """按房间号查人：先报"哪条走廊的哪间房"，取人后再看 evidence。"""
    return [r for r in records if r["rooms"].get(spec_id) == level]


def lookup_room(records: Sequence[dict], key: str,
                frame: Optional[str] = None) -> List[dict]:
    """按**绝对坐标**查人（容器房间号，如 'A1:3|A2:5'）。

    给了 `frame` 就只在该坐标系里查——**跨 frame 的房间号不可比**，
    root 的 `A1:3` 与子房子的 `H1.1-L:3` 是两回事。
    """
    out = [r for r in records if r["room_key"] == key]
    if frame is not None:
        out = [r for r in out if r.get("frame") == frame]
    return out
