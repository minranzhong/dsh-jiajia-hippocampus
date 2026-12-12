r"""replay.py —— 睡眠重放层：向量缓存、双层编码、高频遍历消化。

设计原理（生物海马体尖波涟漪重放机制的工程翻译）：
  · 缓存先行：向量算一次即可，高频遍历＝关系计数累加——消化体现在
    关系表，不体现在 CPU；
  · 双层编码正交：字面层（ngram128-v1）与语义层（corpus 向量）是两个
    坐标系，靠 coord_id.encoder 天然隔离，永不混算；
  · 关系＝重复的产物：单次命中只是表面，count 堆到门槛才是成熟的
    结构联系（选择性巩固由 weights 表达）；
  · 一切产物是候选（writable=False），永不写回坐标层。

组件：
  ① CorpusSemanticEncoder —— 语义层适配器：读外部 json 向量库，fp 含
     真实维度与条目数（坐标系以实测为准，不按名字假设）；缺条返回零向量
     → read 判 zero-vector → 如实"待语义"，不硬判。
  ② VectorCache —— 按 encoder fp 分命名空间的落盘缓存；每条文本只算一次。
  ③ LinkStore —— pair(a,b)→count/best_sim/first/last；mature(k) 输出已
     消化的结构联系；decay/wake 实现干扰性遗忘（dormant≠删除）。
  ④ sweep()/HippoIndex —— 矩阵引擎一次乘方完成全库定房，rounds 为计数
     累加；origin 维度与编码器不合时自动降 relative 并留痕
     （换编码器＝换坐标系，不许偷用另一层的冻结件）。

route_layer/house2/subtitle/semantic_of/carry —— 双层协作协议：
字面＝事件的名字与意义，语义＝具体怎么做；定房唯一判 sin≤radius，
档位歧义弃权（margin），字面回查作压舱石，测不出如实说。
"""
from __future__ import annotations

import json
import math
import os
import time
from dataclasses import replace
from pathlib import Path
from typing import Dict, List, Optional, Sequence

from .encoder import Encoder, cosine
from .read import read
from .spec import RulerSpec
from .store import address, room_key

MATURE_COUNT = 3          # 关系被独立重放≥3 次＝消化（成熟度门槛，可调）
MAX_ROOM = 64             # 单房配对上限（云端审计：同房 n² 物化爆内存）


def _atomic_write(path: Path, text: str) -> None:
    """云端审计高危①：write_text 全量覆盖非原子，中断即毁库。
    先写 .tmp 再 os.replace——文件系统级原子换身，断电不坏。"""
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


class CorpusSemanticEncoder:
    """语义层适配器：吃现成语义向量 corpus（开发主仓只读），实现 Encoder 协议。"""

    name = "corpsem"

    def __init__(self, corpus_path: Path):
        raw = json.loads(Path(corpus_path).read_text(encoding="utf-8"))
        self.m: Dict[str, List[float]] = {
            k: v for k, v in raw.items() if isinstance(v, list) and len(v) >= 2}
        self.dim = len(next(iter(self.m.values()))) if self.m else 0
        # 维度写进 fp：实测这份 corpus 是 1024 维（不是想当然的 768）——
        # fp 必须反映真实坐标系，不许按名字猜
        self.fp = f"corpsem{self.dim}-n{len(self.m)}"

    def encode(self, text: str) -> List[float]:
        v = self.m.get(text)
        if v is None:
            return [0.0] * self.dim          # 缺条＝零向量→读判 zero-vector→待语义
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / n for x in v]

    def has(self, text: str) -> bool:
        return text in self.m


class VectorCache:
    """text→向量 的落盘缓存，按 encoder fp 分命名空间（两层永不同池）。"""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.data: Dict[str, Dict[str, List[float]]] = {}
        if self.path.is_file():
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
        self.hits = 0
        self.misses = 0

    def get(self, fp: str, text: str) -> Optional[List[float]]:
        v = self.data.get(fp, {}).get(text)
        if v is None:
            self.misses += 1
            return None
        self.hits += 1
        return v

    def put(self, fp: str, text: str, vec: Sequence[float]) -> None:
        self.data.setdefault(fp, {})[text] = [round(float(x), 5) for x in vec]

    def save(self) -> None:
        _atomic_write(self.path, json.dumps(self.data))


class LinkStore:
    """关系积累：谁和谁被同一房间收留过几次——这就是"结构联系"的实体。"""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.links: Dict[str, dict] = {}
        if self.path.is_file():
            self.links = json.loads(self.path.read_text(encoding="utf-8"))

    @staticmethod
    def _key(a: str, b: str) -> str:
        return "||".join(sorted((a, b)))

    def record(self, a: str, b: str, sim: float, frame: str,
               times: int = 1) -> None:
        """记一次同房；times＝T1 优先级带来的多遍重放（一次调用累加）。"""
        k = self._key(a, b)
        today = time.strftime("%Y-%m-%d")
        it = self.links.get(k)
        if it is None:
            self.links[k] = {"a": min(a, b), "b": max(a, b), "count": times,
                             "best_sim": round(sim, 4), "frame": frame,
                             "first": today, "last": today}
        else:
            it["count"] += times
            it["best_sim"] = max(it["best_sim"], round(sim, 4))
            it["last"] = today
            it.pop("dormant", None)          # 被重放＝自动苏醒（记住才需要反复）
            it.pop("misses", None)

    def decay(self, window_days: int = 30, cycles: int = 2) -> dict:
        """**T6 干扰性遗忘**：一个睡眠周期（window）没被重放的关系记一次 missed；
        连续 cycles 次 → dormant（休眠）。休眠≠删除——可 wake 唤醒，删除纪律不变。"""
        import datetime as _dt
        now = _dt.date.today()
        n_dorm, n_wake_ready = 0, 0
        for it in self.links.values():
            try:
                last = _dt.date.fromisoformat(it.get("last", it["first"]))
            except ValueError:
                continue
            if (now - last).days > window_days:
                it["misses"] = it.get("misses", 0) + 1
                if it["misses"] >= cycles:
                    it["dormant"] = True
                    n_dorm += 1
            else:
                n_wake_ready += 1
        return {"total": len(self.links), "dormant_now": n_dorm,
                "active": n_wake_ready, "window_days": window_days}

    def wake(self, a: str, b: str) -> bool:
        """唤醒休眠关系（重放即活；显式唤醒留审计）。"""
        it = self.links.get(self._key(a, b))
        if it and it.get("dormant"):
            it.pop("dormant"); it.pop("misses")
            it["last"] = time.strftime("%Y-%m-%d")
            return True
        return bool(it)

    def mature(self, k: int = MATURE_COUNT) -> List[dict]:
        out = [it for it in self.links.values()
               if it["count"] >= k and not it.get("dormant")]
        out.sort(key=lambda x: (-x["count"], -x["best_sim"]))
        return out

    def save(self) -> None:
        _atomic_write(self.path,
                      json.dumps(self.links, ensure_ascii=False, indent=1))


def sweep(specs: Sequence[RulerSpec], texts: Sequence[str], enc: Encoder,
          links: LinkStore, cache: Optional[VectorCache] = None) -> dict:
    """一次睡眠遍历：尺系定档（走缓存）→ 同房两两记关系 → 统计。

    **换编码器＝换坐标系（实证发现）**：字面层冻结的 origin 是 128 维 n-gram 向量，
    直接进语义层（这份 corpus 实测 1024 维）会让 ladder 维度炸裂。这里自动把
    维度不合的 origin 降为 relative（语义层自己的临时原点）并计数留痕——
    语义层要发绝对坐标，得在语义空间**重新冻结**，不许偷用字面层的冻结件。
    """
    fp = getattr(enc, "fp", "unknown")
    dim = getattr(enc, "dim", 0)
    work: List[RulerSpec] = []
    rel_reset = 0
    for sp in specs:
        if sp.origin is not None and dim and len(sp.origin) != dim:
            work.append(replace(sp, origin=None))
            rel_reset += 1
        else:
            work.append(sp)
    h0 = cache.hits if cache else 0
    m0 = cache.misses if cache else 0
    if cache is not None:
        for t in texts:
            if cache.get(fp, t) is None:
                cache.put(fp, t, enc.encode(t))
    res = address([{"text": t} for t in texts], work, enc)
    by_room: Dict[str, List[dict]] = {}
    orphan = 0
    for rec in res["records"]:
        # 同房＝**所有尺**（坐标尺 room 区＋域尺 rooms 区）落位组合相同；
        # 只看 room 会让纯 domain 尺的重放永远无房可归（实测 bug，已修）
        hit = {k: v for k, v in {**rec["room"], **rec["rooms"]}.items()
               if v is not None}
        key = room_key(hit) if hit else "-"
        if key == "-":
            orphan += 1
            continue
        by_room.setdefault(key, []).append(rec)
    pairs = 0
    for key, members in by_room.items():
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                a, b = members[i], members[j]
                va = (cache.get(fp, a["text"]) if cache else None) or enc.encode(a["text"])
                vb = (cache.get(fp, b["text"]) if cache else None) or enc.encode(b["text"])
                links.record(a["text"], b["text"], cosine(va, vb), key)
                pairs += 1
    return {"swept": len(texts), "housed": len(texts) - orphan, "orphan": orphan,
            "rooms": len(by_room), "pairs_recorded": pairs,
            "origin_rel_reset": rel_reset,
            "cache_hits": (cache.hits if cache else 0) - h0,
            "cache_misses": (cache.misses if cache else 0) - m0}


def house2(text: str, sem_specs: Sequence[RulerSpec], lit_specs: Sequence[RulerSpec],
           sem: CorpusSemanticEncoder, lit_enc: Encoder,
           margin: float = 0.03) -> dict:
    """**双层入住：把字面的房子搬到语义上**（实证确立）。

    房子结构不变——同尺、同档、同房间号；语义层只是吸附更强的门。
    防幻觉靠三道闸，全在字面容器的形状里进行：

      ① 语义吸附：`sin(=distance) <= radius`（语义空间校准值），宽进；
      ② **档位歧义弃权**：同一把尺 top1−top2 的 cos 差 < margin ⇒ 不判——
         语义 cos 密集（p50≈0.45），差得太小的两档就是"cos 检索乱跑"的现场，
         宁可不入住，也不许飘进错误的房间（L5 精神）；
      ③ **字面回查（容器/压舱石）**：字面层认得出且同档 ⇒ `consensus`（事实）；
         字面认得出但不同档 ⇒ **以字面为准**，语义票降为假设（字面不撒谎）；
         字面认不出 ⇒ `semantic_only`（吸附成功但未回查＝假设，待验证）。

    返回 verdict ∈ {consensus, semantic_only, conflict, abstain, none}。
    """
    v = sem.encode(text)
    if all(x == 0.0 for x in v):
        return {"verdict": "none", "note": "语义库没这条——待语义，不猜"}
    best = None
    anchors_missing = 0
    for sp in sem_specs:
        if not all(sem.has(a) for a in sp.anchors.values()):
            anchors_missing += 1     # 锚句不在库＝这把尺在语义层是空房子，不算吸附
            continue
        cs = sorted(((cosine(v, sem.encode(a)), l)
                     for l, a in sp.anchors.items()), reverse=True)
        c1, l1 = cs[0]
        c2 = cs[1][0] if len(cs) > 1 else 0.0
        sin1 = math.sqrt(max(0.0, 1.0 - c1 * c1))
        if sin1 > sp.radius:
            continue
        if c1 - c2 < margin:
            return {"verdict": "abstain", "ruler": sp.id,
                    "note": "top1-top2 cos 差 %.3f < margin=%.3f，"
                            "档位歧义弃权——这就是防 cos 乱跑的闸" % (c1 - c2, margin)}
        if best is None or c1 > best[2]:
            best = (sp.id, l1, c1)
    if best is None:
        why = "语义也没吸附（离所有在库房子都远）"
        if anchors_missing:
            why += (f"；注意：{anchors_missing} 把尺的锚句不在语义库——"
                    "空房子不参与吸附，这不是文本的问题")
        return {"verdict": "none", "note": why}
    sid, lvl, c1 = best
    lit = None
    for sp in lit_specs:
        if sp.id == sid:
            lit = read(text, sp, lit_enc)["level"]
    if lit is not None and lit == lvl:
        return {"verdict": "consensus", "room": f"{sid}:{lvl}",
                "cos": round(c1, 3), "note": "双层合票＝事实"}
    if lit is not None:
        return {"verdict": "conflict", "room": f"{sid}:{lvl}",
                "literal_room": f"{sid}:{lit}",
                "note": "字面意见为准（字面不撒谎），语义票降为假设"}
    return {"verdict": "semantic_only", "room": f"{sid}:{lvl}",
            "cos": round(c1, 3), "note": "吸附成功但字面未回查＝假设，待验证"}


def subtitle(state_text: str, lit_specs: Sequence[RulerSpec],
              lit_enc: Encoder) -> List[dict]:
    """①读事件名：字面向量＝**事件的名字与意义**（实证确立）。

    系统读字面即知当前在做什么事件——字面层把当前状态对上"这是哪件事、
    这件事叫什么"。房间号即事件身份；对不上就如实说"字幕没亮"，不硬编。
    """
    out = []
    for sp in lit_specs:
        r = read(state_text, sp, lit_enc)
        if r["level"] is not None:
            out.append({"room": f"{sp.id}:{r['level']}", "ruler": sp.name,
                        "name": sp.anchors[r["level"]]})
    return out


def semantic_of(rooms: Sequence[str], sem_specs: Sequence[RulerSpec],
                sem: CorpusSemanticEncoder,
                corpus_texts: Sequence[str]) -> Dict[str, List[str]]:
    """②通过字面找语义：拿着事件名进语义空间，看"这件事具体怎么做"。

    同一房间号在语义层里的全部条目＝这件事的做法空间（具体怎么做都在这里）。
    """
    out: Dict[str, List[str]] = {}
    for room in rooms:
        sid, _, lvl = room.partition(":")
        sp = next((s for s in sem_specs if s.id == sid), None)
        if sp is None:
            continue
        got = []
        for t in corpus_texts:
            r = read(t, sp, sem)
            if r["level"] is not None and str(r["level"]) == lvl:
                got.append(t)
        out[room] = got[:8]
    return out


def carry(state_text: str, room: str, sem_specs: Sequence[RulerSpec],
          sem: CorpusSemanticEncoder) -> dict:
    """③拿着当前状态去那个房间做事。

    房子＝"系统在做这件事"的准确概念撑起的空间：状态进房后语义最近邻仍在房内
    ⇒ 怎么做都在这个空间下做，**不会乱跑**（不是拦出来的，是事件概念撑住的）；
    若最近邻落到别的房间 ⇒ 如实报"状态在飘"，先回字幕核对在做哪件事。
    """
    sid, _, lvl = room.partition(":")
    sp = next((s for s in sem_specs if s.id == sid), None)
    if sp is None:
        return {"ok": False, "room": room, "note": "语义层没有这把尺"}
    r = read(state_text, sp, sem)
    landed = r["level"]
    if landed is not None and str(landed) == lvl:
        return {"ok": True, "room": room,
                "note": "状态在事件空间内——怎么做都不会乱跑，放手做"}
    if landed is None:
        return {"ok": True, "room": room, "loose": True,
                "note": "状态未被别的房间吸走，仍在本事件空间内做事"}
    return {"ok": False, "room": room, "drift_to": f"{sid}:{landed}",
            "note": "状态在飘：语义最近邻落到别的房间——先回字幕核对在做哪件事"}


class HippoIndex:
    """**向量检索引擎**：锚矩阵化，一次矩阵乘完成全库定房。

    设计依据：你这三天一直在说现在清晰了分层了也不会让字面到那套会因为
    向量检索失去高效性（极短时间内跑出 100 遍以上的高频遍历睡眠整理）"
    ——本类就是那句承诺的兑现与实测对象。

    为什么分层之后检索不拖垮字面：
      · 锚集与文本各自矩阵化（建一次），定房＝一次 `X @ A.T`，
        纯 Python 逐对 cos 的旧路不再走；
      · sin 一刀切与 margin 弃权全在矩阵结果上做（L2/L3 纪律不变）；
      · **高频睡眠＝计数累加**：assign 是确定性的，跑 100 遍不重复计算，
        只把同房 pair 的 count 累上去——"消化"体现在关系表，不体现在 CPU；
      · 字面层（128 维）与语义层（1024 维）各建一个实例，互不共用索引。
    """

    def __init__(self, specs: Sequence[RulerSpec], enc: Encoder,
                 margin: float = 0.03) -> None:
        import numpy as np
        self.np = np
        self.enc = enc
        self.margin = margin
        self.specs = list(specs)
        rows, meta = [], []
        for sp in self.specs:
            for lvl in sp.levels():
                v = enc.encode(sp.anchors[lvl])
                if all(x == 0.0 for x in v):
                    continue                     # 零锚不进索引（L7：无锚无房）
                rows.append(v)
                meta.append((sp.id, lvl))
        if not rows:
            raise ValueError("索引里没有可用锚——先检查编码器与锚句")
        A = np.asarray(rows, dtype=np.float64)
        nrm = np.linalg.norm(A, axis=1, keepdims=True)
        nrm[nrm == 0] = 1.0
        self.A = A / nrm
        self.meta = meta
        self.blocks: Dict[str, List[int]] = {}
        for i, (sid, _l) in enumerate(meta):
            self.blocks.setdefault(sid, []).append(i)
        self.radius = {sp.id: sp.radius for sp in self.specs}

    def embed(self, texts: Sequence[str]):
        X = self.np.asarray([self.enc.encode(t) for t in texts], dtype=float)
        n = self.np.linalg.norm(X, axis=1, keepdims=True)
        n[n == 0] = 1.0
        return X / n

    def assign(self, X) -> List[Dict[str, tuple]]:
        """一次矩阵乘 → 每条文本在每把尺上的定房：(level|None, cos|原因)。"""
        S = X @ self.A.T
        out = []
        for ti in range(S.shape[0]):
            rooms: Dict[str, tuple] = {}
            for sp in self.specs:
                idx = self.blocks.get(sp.id)
                if not idx:
                    rooms[sp.id] = (None, "no-anchor")
                    continue
                s = S[ti, idx]
                order = self.np.argsort(s)[::-1]
                c1 = float(s[order[0]])
                c2 = float(s[order[1]]) if len(order) > 1 else 0.0
                sin1 = math.sqrt(max(0.0, 1.0 - c1 * c1))
                if sin1 > self.radius[sp.id]:
                    rooms[sp.id] = (None, "outside")
                elif c1 - c2 < self.margin:
                    rooms[sp.id] = (None, "abstain")
                else:
                    rooms[sp.id] = (self.meta[idx[int(order[0])]][1], round(c1, 4))
            out.append(rooms)
        return out

    def sleep(self, texts: Sequence[str], links: LinkStore,
              rounds: int = 100, weights: Optional[Sequence[float]] = None) -> dict:
        """高频睡眠遍历：定房一次，关系计数累加 rounds 遍（消化＝count 堆上去）。

        **T1 调制层**：给 `weights`（importance×新近度×冲突度，每条一个 ≥0 值）
        后，每条的重放遍数＝rounds×(1+w)——**重要的多放几遍**，生物的重放
        本来就偏心（情绪/奖赏标记决定优先级）；pair 的有效遍数取两端较小值。
        """
        t0 = time.perf_counter()
        if weights is not None and len(weights) != len(texts):
            raise ValueError(f"weights 长度 {len(weights)} ≠ texts 长度 "
                             f"{len(texts)}（云端审计：静默 IndexError 不如当场报错）")
        X = self.embed(texts)
        rooms = self.assign(X)
        keyed: Dict[str, List[int]] = {}
        orphan = 0
        for i, rm in enumerate(rooms):
            hit = {sid: lvl for sid, (lvl, _c) in rm.items() if lvl is not None}
            if not hit:
                orphan += 1
                continue
            key = "|".join(f"{k}:{v}" for k, v in sorted(hit.items()))
            keyed.setdefault(key, []).append(i)
        if weights is None:
            per = [rounds] * len(texts)
        else:
            per = [max(1, round(rounds * (1.0 + w))) for w in weights]
        # 云端审计：pairs 全量物化在巨房下 n²/2 爆内存——改为逐房即时记录，
        # 单房超 MAX_ROOM 截到上限并如实计数 truncated
        n_pairs = 0
        truncated = 0
        for key, ids in keyed.items():
            if len(ids) > MAX_ROOM:
                truncated += len(ids) - MAX_ROOM
                ids = ids[:MAX_ROOM]
            for a in range(len(ids)):
                for b in range(a + 1, len(ids)):
                    ia, ib = ids[a], ids[b]
                    links.record(texts[ia], texts[ib],
                                 float(X[ia] @ X[ib]), key,
                                 times=min(per[ia], per[ib]))
                    n_pairs += 1
        ms = round((time.perf_counter() - t0) * 1000, 1)
        return {"texts": len(texts), "housed": len(texts) - orphan,
                "orphan": orphan, "rooms": len(keyed), "pairs": n_pairs,
                "truncated": truncated,
                "rounds": rounds, "prioritized": weights is not None,
                "ms": ms,
                "rounds_per_sec": round(rounds / (ms / 1000.0), 1) if ms else None}


def route_layer(text: str, sem: CorpusSemanticEncoder,
                lit_specs: Sequence[RulerSpec], sem_specs: Sequence[RulerSpec],
                lit_enc: Encoder) -> dict:
    """双层路由：字面倾向→字面层入住；抽象→语义层检索；语义缺条→如实待语义。"""
    if sem.has(text):
        rec = read(text, sem_specs[0], sem) if sem_specs else {}
        return {"layer": "semantic", "fp": sem.fp,
                "level": rec.get("level") if rec else None,
                "note": "抽象/语义偏检索——语义层单独坐标系，不与字面打架"}
    rec = read(text, lit_specs[0], lit_enc) if lit_specs else {}
    return {"layer": "literal", "fp": getattr(lit_enc, "fp", "?"),
            "level": rec.get("level") if rec else None,
            "note": "字面偏——先住字面层；语义缓存没有这条，不冒充语义结果"}
