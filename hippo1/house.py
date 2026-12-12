# -*- coding: utf-8 -*-
"""house.py —— 递归造房子：接住"没量出"的向量，不硬塞

设计方 2026-12-08 定稿的第三层（前两层见 spec/store）：

  "如果通过尺子没有量出（切分入住）的向量不要硬塞，因为在数学上他们就是在里
    主流向量远，如果硬塞才会是让这部分向量失去自己的坐标（身份）。解决办法是在
    通用尺子上找几个向量入住能用的尺子，这样形成像 xyz 那种稳定真正扩展出原有
    坐标体积。其实就是类似于模型参数逻辑神经，只不过对于坐标上衍生的尺子有了
    原点（当前 xyz 坐标），距离才有意义。然后构造出新的房子去真正接着这些没有
    地方住的向量。"

三条铁律落成代码：

**S1 不硬塞**：任何尺都读不出来的向量进 `orphans`，状态是**明确的"未入住房"**，
绝不改半径、绝不降门槛把它塞进现有房间。它此刻的身份＝"物理出处 + 到各尺的距离剖面"。

**S2 距离剖面即流浪坐标**：orphan 虽无房间号，但有 `profile = {尺: distance}`。
剖面相近的 orphan 是"同类"；只有当它们**彼此能互相入住**（两两 distance ≤ radius）时，
才允许在它们身上立新尺——这就是"找几个向量入住能用的尺子"。

**S3 衍生尺带原点**：新尺 `origin` 冻结为**该簇的质心向量**，父房间坐标记在 `origin_room`。
于是新房子是**局部坐标系**：距离相对于本簇中心才有意义，地址分层为
`父房间键 > 子房间号`（像"3栋2单元501"）。

递归：子房子里仍未入住的，继续往下造，直到 `max_depth` 或无簇可成。
"""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

from .encoder import Encoder, NGramEncoder, cosine
from .gate import accept as gate_accept
from .read import read, ruler_coord
from .spec import RulerSpec
from .store import ROOT_FRAME, address, room_key

MAX_DEPTH = 3
TOL = 0.15          # 距离剖面相似度容差（剖面空间欧氏距离）
MIN_CLUSTER = 2     # 成簇最低条数（1 条孤点不造房子）


def _profile(rec: dict, spec_ids: Sequence[str]) -> Tuple[float, ...]:
    """流浪坐标：到每把尺的距离。轴与域都要，缺的按 1.0（最远）计。"""
    out = []
    for sid in spec_ids:
        d = 1.0
        if sid in rec.get("evidence", {}):
            d = rec["evidence"][sid]["distance"]
        elif sid in rec.get("room_evidence", {}):
            d = rec["room_evidence"][sid]["distance"]
        out.append(float(d))
    return tuple(out)


def _profile_dist(a: Tuple[float, ...], b: Tuple[float, ...]) -> float:
    return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5


def cluster_orphans(records: Sequence[dict], spec_ids: Sequence[str],
                    tol: float = TOL) -> List[List[dict]]:
    """按距离剖面贪心聚簇（不引入任何外部依赖）。"""
    clusters: List[dict] = []
    for rec in records:
        pf = _profile(rec, spec_ids)
        for c in clusters:
            if _profile_dist(pf, c["center"]) <= tol:
                c["members"].append(rec)
                n = len(c["members"])
                c["center"] = tuple((c["center"][i] * (n - 1) + pf[i]) / n
                                    for i in range(len(pf)))
                break
        else:
            clusters.append({"center": pf, "members": [rec]})
    return [c["members"] for c in clusters]


def _pick_anchors(texts: Sequence[str], k: int,
                  enc: Encoder) -> List[str]:
    """选锚：先取簇内最居中者（代表），再最远点采样（保证覆盖面）。"""
    uniq = list(dict.fromkeys(texts))
    if len(uniq) <= k:
        return uniq
    vecs = {t: enc.encode(t) for t in uniq}
    first = max(uniq, key=lambda t: sum(cosine(vecs[t], vecs[u]) for u in uniq))
    chosen = [first]
    while len(chosen) < k:
        cand = max((t for t in uniq if t not in chosen),
                   key=lambda t: min(cosine(vecs[t], vecs[c]) for c in chosen))
        chosen.append(cand)
    return chosen


def _centroid(texts: Sequence[str], enc: Encoder) -> Optional[List[float]]:
    vecs = [enc.encode(t) for t in texts]
    if not vecs:
        return None
    dim = len(vecs[0])
    return [sum(v[d] for v in vecs) / len(vecs) for d in range(dim)]


def mutual_ok(cluster: Sequence[dict], enc: Encoder,
              radius: float) -> Tuple[bool, Optional[str]]:
    """**成簇的硬条件**：成员彼此"入住能用"。

    判据是**成员两两之间**的距离，不是"能不能被自己当锚的尺读出来"——
    后者永远成立（锚句读自己 cos=1），会把互不相干的孤儿硬凑成一把假尺。
    要求：平均两两距离 ≤ radius（真·互相住得进去），
    且每个成员至少有一个同伴在半径内（不许只靠链式拉远混进来）。
    """
    import math
    texts = [r["text"] for r in cluster]
    vecs = [enc.encode(t) for t in texts]
    dists: List[float] = []
    lonely: Optional[str] = None
    for i, vi in enumerate(vecs):
        near_one = False
        for j, vj in enumerate(vecs):
            if i == j:
                continue
            d = math.sqrt(max(0.0, 1.0 - cosine(vi, vj) ** 2))
            dists.append(d)
            if d <= radius:
                near_one = True
        if not near_one and lonely is None:
            lonely = texts[i]
    if not dists:
        return False, "簇内只有 1 条，无从互测"
    mean = sum(dists) / len(dists)
    if lonely is not None:
        return False, f"'{lonely}' 半径内没有任何同伴（孤立点不造房子）"
    if mean > radius:
        return False, f"簇内平均互距 {mean:.4f} > 半径 {radius:.4f}（彼此住不进去）"
    return True, None


def derived_spec(cluster: Sequence[dict], house_id: str, enc: Encoder,
                 radius: float, k: int = 5) -> Optional[RulerSpec]:
    """用簇内向量立一把**局部尺（derived）**；过不了 A3/A5 就不立（宁缺勿滥）。

    设计方 12-08 纠正：通用轴（axis）是**给尺子住的、给尺子意义的坐标**，由人钦定且冻结，
    **不许被自动扩张**——"如果是同一个 xyz 体系出来的尺子，那么将来多次无关轴
    绝对会让向量或者 ai 失去真正方向，以为自己上在比如通用尺子下的向量"。
    所以新房子用 `role="derived"`：**它给的坐标只是这把尺自己的绝对坐标**
    （配冻结原点＝父坐标），只在本 frame 内有效，绝不并入通用 xyz 体系。
    """
    texts = [r["text"] for r in cluster]
    anchors_text = _pick_anchors(texts, min(k, len(texts)), enc)
    if len(anchors_text) < 2:
        return None
    origin = _centroid(anchors_text, enc)
    spec = RulerSpec(
        id=f"{house_id}-L", name=f"{house_id} 局部尺（{len(anchors_text)} 锚）",
        kind="degree", role="derived",
        anchors={i + 1: t for i, t in enumerate(anchors_text)},
        ticks={i + 1: float(i + 1) for i in range(len(anchors_text))},
        origin=origin, radius=radius,
    )
    res = gate_accept(spec, enc)
    if not res["checks"]["A3_不撞车"]["pass"] or not res["checks"]["A5_自指"]["pass"]:
        return None
    return spec


def _mutual_fit(cluster: Sequence[dict], spec: RulerSpec,
                enc: Encoder) -> List[dict]:
    """只保留"真的能被这把新尺接住"的成员（互相入住才算成簇）。"""
    kept = []
    for rec in cluster:
        if read(rec["text"], spec, enc)["level"] is not None:
            kept.append(rec)
    return kept


def build_houses(items: Sequence, specs: Sequence[RulerSpec],
                 enc: Optional[Encoder] = None, max_depth: int = MAX_DEPTH,
                 tol: float = TOL, min_cluster: int = MIN_CLUSTER,
                 radius: float = 0.7071) -> dict:
    """递归造房子。返回房子树：根房子装下所有能被现有尺接住的，其余为 orphan 并尝试造子房子。"""
    e = enc or NGramEncoder()
    used_spec_ids = [sp.id for sp in specs]
    # 通用轴＝给尺子住的固定坐标系（人钦定、冻结）；衍生尺永不并入，只用来做 A7 定位检验
    root_axes = [sp for sp in specs if sp.role == "axis"]

    def _house(batch: Sequence, cur_specs: Sequence[RulerSpec],
               depth: int, house_id: str, parent_key: Optional[str],
               origin_room: Optional[Dict[str, Optional[int]]],
               frame: str = ROOT_FRAME) -> dict:
        addr = address(batch, cur_specs, e, frame)
        spec_ids = used_spec_ids + [sp.id for sp in cur_specs if sp.id not in used_spec_ids]
        settled, orphans = [], []
        for rec in addr["records"]:
            # 标准向量所在即房子：坐标尺给房间号与域尺给房间号，**都算入住**
            # （实证确立）
            if rec["absorbed"]:
                rec["state"] = "settled"
                settled.append(rec)
            else:
                rec["state"] = "orphan"
                orphans.append(rec)

        node = {
            "id": house_id, "parent": parent_key, "depth": depth, "frame": frame,
            "origin_room": origin_room, "room_key": room_key(origin_room or {}),
            "specs": [{"id": sp.id, "role": sp.role, "radius": round(sp.radius, 4),
                       "origin": f"{sp.origin_mode()}:{sp.origin_fp(e)}"}
                      for sp in cur_specs],
            "settled": settled, "orphans": orphans, "children": [],
            "summary": {"total": len(addr["records"]), "settled": len(settled),
                        "orphans": len(orphans), "depth": depth, "frame": frame},
            "coord_id": addr["coord_id"],
        }

        if orphans and depth < max_depth:
            clusters = [c for c in cluster_orphans(orphans, spec_ids, tol)
                        if len(c) >= min_cluster]
            node["summary"]["clusters"] = len(clusters)
            for i, cluster in enumerate(clusters, 1):
                sub_id = f"{house_id}.{i}"
                ok, why = mutual_ok(cluster, e, radius)
                if not ok:
                    node["summary"].setdefault("rejected_clusters", []).append(
                        {"cluster": i, "members": len(cluster), "why": why})
                    continue
                sub = derived_spec(cluster, sub_id, e, radius)
                if sub is None:
                    node["summary"].setdefault("rejected_clusters", []).append(
                        {"cluster": i, "members": len(cluster),
                         "why": "新尺过不了 A3/A5（撞车或房间号不自洽）"})
                    continue
                # ── A7 尺定位：新尺若在**通用轴**上读得出坐标，说明这批向量本来
                #    就有房子，应当归并；硬立新尺＝往体系里插无关轴，会让向量/AI
                #    失去真正方向（实证确立）
                rc = ruler_coord(sub, root_axes, e)
                hits = {k: {"centroid": v["centroid_level"], "anchors": v["anchor_hits"]}
                        for k, v in rc.items() if v["in_system"]}
                if hits:
                    node["summary"].setdefault("rejected_clusters", []).append(
                        {"cluster": i, "members": len(cluster), "ruler_coord": rc,
                         "why": f"新尺在通用轴上已有坐标 {hits} ⇒ 本该归并进现有房子，"
                                "不许另立（防无关轴污染 xyz 体系）"})
                    continue
                kept = _mutual_fit(cluster, sub, e)
                if len(kept) < min_cluster:
                    node["summary"].setdefault("rejected_clusters", []).append(
                        {"cluster": i, "members": len(cluster), "fitted": len(kept),
                         "why": "簇内互相入住不足，成不了尺（距离太远）"})
                    continue
                center_room = cluster[0].get("room") or {}
                node["children"].append(
                    _house(kept, [sub], depth + 1, sub_id,
                           (parent_key + " > " + sub_id) if parent_key else sub_id,
                           center_room, frame=sub_id))
        else:
            node["summary"]["clusters"] = 0

        # 已被子房子接住的记录，不再算本房子的孤儿（它现在有分层地址）
        # 注意：子房子会重新 address，记录是新 dict，只能按文本对齐
        if node["children"]:
            housed_texts = set()
            for ch in node["children"]:
                housed_texts |= {r["text"] for r in ch["settled"]}
            before = len(node["orphans"])
            node["orphans"] = [r for r in node["orphans"]
                               if r["text"] not in housed_texts]
            node["summary"]["delegated"] = before - len(node["orphans"])
            node["summary"]["orphans"] = len(node["orphans"])
        return node

    root = _house(list(items), list(specs), 0, "H1", None, {})

    def _count(node: dict) -> Dict[str, int]:
        acc = {"houses": 1, "settled": node["summary"]["settled"],
               "orphans": len(node["orphans"])}
        for ch in node["children"]:
            sub = _count(ch)
            for k in acc:
                acc[k] += sub[k]
        return acc

    return {"root": root, "totals": _count(root),
            "encoder": e.fp, "policy": {"max_depth": max_depth, "tol": tol,
                                        "min_cluster": min_cluster,
                                        "radius": radius}}


def flatten(node: dict, out: Optional[List[dict]] = None) -> List[dict]:
    """把房子树压成记录清单，每条带分层地址。"""
    out = [] if out is None else out
    for rec in node["settled"]:
        out.append({**rec, "house": node["id"], "address": node["parent"]})
    for rec in node["orphans"]:
        out.append({**rec, "house": node["id"], "address": node["parent"],
                    "state": "orphan"})
    for ch in node["children"]:
        flatten(ch, out)
    return out
