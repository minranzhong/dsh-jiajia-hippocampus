# -*- coding: utf-8 -*-
"""registry.py —— 尺子注册表：把"尺子的名字/概念"登记进通用房子

设计方 2026-12-08 第五段定稿：

  "思路就是通用房子解决大部分向量，至于个人需求要么自己单单独写让它自己玩自己的，
    要么在通用房子登记这个尺子的概念，就比如火车的型号这种很不常见的尺子，
    把这个尺子的名字登记到通用房间，这样才能调用该常用向量是到向量参考本尺子的
    活动（整理推理，熔炼等等）。为什么要注册就是怕哪天有几个尺子非常像，
    没有其他尺子（比如通用尺子大房间），导致想 cos 检索那样语意相似过头错乱。"

拆开就是三件事：

**① 两条路，只能选一条**
  - `owner="personal"`：自己单独写、**自己玩自己的**（独立 frame，不进通用调用）
  - `owner="common"`  ：把**尺子的名字/概念登记到通用房子**，从此可被调用
    （火车的型号这种很不常见的尺子也登记，否则将来向量来了没人知道有这把尺）

**② 注册是为了"可调用"**
  登记之后，常用向量到来时才能被**路由**去参考本尺子，用于整理／推理／熔炼等活动
  （`Registry.route()`）。没登记的尺＝不存在，向量永远不会去找它。

**③ 注册的根本理由＝防"语义相似过头错乱"**
  怕的是哪天出现几把**非常像**的尺子，而**没有第三方参照**（比如通用尺子大房间）
  能把它们分开——那就会退化成 cos 检索的老病：相似度过高、无法区分、互相错乱。
  所以注册闸 R4 是硬的：**两把尺若相似过头，必须存在一根通用轴能把它们分开**，
  分不开就**拒绝登记**（宁可不注册，也不许留下一对无法区分的尺）。

字段命名对齐母体注册表 `尺子_自定义长期.json`（schema `custom-long-ruler-registry/1.0`）：
`id / name / anchors / version / created_at / frozen_at / archived / history`，
母体的 `direction` 在这里叫 `concept`（尺子概念的登记名），母体的 `meta_B` 对应 `gate`。
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Sequence

from .encoder import Encoder, NGramEncoder
from .gate import accept as gate_accept
from .read import read, ruler_coord
from .spec import RulerSpec, SpecError
from .store import ROOT_FRAME, address, room_short

SCHEMA = "hippo1-ruler-registry/1.0"


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


@dataclass
class RegistryEntry:
    """一把尺在注册表里的登记项（登记的是**名字与概念**，尺身随附以便调用）。"""
    id: str
    name: str
    concept: str = ""                     # 母体叫 direction：这把尺量的是什么概念
    role: str = "domain"                  # axis | domain | derived
    owner: str = "common"                 # common（登记进通用房子）| personal（自己玩自己的）
    frame: str = ROOT_FRAME
    spec: dict = field(default_factory=dict)          # RulerSpec.to_json()
    coord_id: dict = field(default_factory=dict)      # 冻结身份：encoder/anchor/origin/radius
    ruler_coord: dict = field(default_factory=dict)   # 这把尺在通用轴上的意义坐标
    distinguishable_by: List[str] = field(default_factory=list)  # 靠哪根轴与相似尺分开
    gate: dict = field(default_factory=dict)          # 七问回执（母体的 meta_B）
    version: int = 1
    created_at: str = ""
    frozen_at: Optional[str] = None
    archived: bool = False
    history: List[dict] = field(default_factory=list)

    def to_spec(self) -> RulerSpec:
        return RulerSpec.from_json(self.spec)


class Registry:
    """尺子注册表 ＝ 通用房子的户籍 ＋ 调用路由表。"""

    def __init__(self, axes: Sequence[RulerSpec] = (), enc: Optional[Encoder] = None):
        self.axes: List[RulerSpec] = [a for a in axes]
        self.entries: Dict[str, RegistryEntry] = {}
        self.enc = enc or NGramEncoder()

    # ------------------------------------------------------------ 相似过头判定
    def _too_similar(self, a: RulerSpec, b: RulerSpec) -> bool:
        """两把尺"非常像"：任一方的锚句在另一方上读得出房间号（＝A6 双向串读）。"""
        for l in a.levels():
            if read(a.anchors[l], b, self.enc)["level"] is not None:
                return True
        for l in b.levels():
            if read(b.anchors[l], a, self.enc)["level"] is not None:
                return True
        return False

    def _separated_by(self, a: RulerSpec, b: RulerSpec) -> List[str]:
        """哪些**通用轴**（排除 a/b 自己）能把这两把尺分开——即第三方参照。"""
        if not self.axes:
            return []
        cand = [ax for ax in self.axes if ax.id not in (a.id, b.id)]
        if not cand:
            return []
        ca, cb = ruler_coord(a, cand, self.enc), ruler_coord(b, cand, self.enc)
        sep = []
        for ax in cand:
            sa = {v for v in ca[ax.id]["anchor_levels"].values() if v is not None}
            sb = {v for v in cb[ax.id]["anchor_levels"].values() if v is not None}
            if sa != sb or ca[ax.id]["in_system"] != cb[ax.id]["in_system"]:
                sep.append(ax.id)
        return sep

    # ------------------------------------------------------------ 身份定级（作者 12-11）
    # 主人授权口令（权责说明第三节；Agent 不得自行注册长期尺——
    # 无主人明文确认，regrade 直接驳回。插件识别这三道，原文留痕备查）
    AUTH_PHRASES = ("【尺子登记授权】", "【海马体注册确认】",
                    "【自定义度量确认】")

    def regrade(self, name: str, to: str, designed_by: str = "",
                std_vectors=None, base=None, auth: str = "") -> dict:
        """晋升/降级尺身份。规则（全部机检）：
        · role=axis 的通用尺**永不晋升永不降级**（恒为通用，拒绝任何改级）；
        · 升 longterm 两个硬条件缺一即拒：
            ① designed_by 非空——大模型认真设计的签名（小模型/临时写的
               只能当临时尺；海马体自造同理）；
            ② std_vectors 非空且逐个文件真实存在——标准向量/标准向量库
               参照（类似编程专业标准向量库；空引用＝空头支票）；
        · 降 temporary 随时可以（临时是默认态）。
        全程留痕 history。"""
        e = self.entries.get(name) or next(
            (v for v in self.entries.values() if v.name == name), None)
        if e is None:
            return {"ok": False, "why": f"未登记的尺：{name}"}
        if e.role == "axis":
            return {"ok": False,
                    "why": "通用尺永不晋升降级（axis 身份由冻结体系给定，"
                           "改级＝污染坐标系）"}
        if to == "temporary":
            e.spec["grade"] = "temporary"
            e.spec.pop("designed_by", None)
            e.spec.pop("std_vectors", None)
            e.history.append({"at": _now(), "op": "regrade", "to": to})
            return {"ok": True, "grade": "temporary"}
        if to != "longterm":
            return {"ok": False, "why": f"非法身份：{to}（axis 不可设｜"
                                        "longterm｜temporary）"}
        reasons = []
        if not any(p in auth for p in self.AUTH_PHRASES):
            reasons.append("缺主人授权口令：长期尺登记必须由主人明文确认"
                           "（三道口令任一，见 说明书/尺子体系权责说明.md）——"
                           "Agent 无权自行注册")
        if not str(designed_by).strip():
            reasons.append("缺设计签名：长期尺必须是大模型认真设计"
                           "（designed_by 填模型名@日期）")
        sv = [str(x) for x in (std_vectors or []) if str(x).strip()]
        if not sv:
            reasons.append("缺标准向量参照：长期尺必须有 std_vectors"
                           "（标准向量/向量库路径，像编程专业标准库那样）")
        from pathlib import Path as _P
        root = _P(base) if base else None
        for pth in sv:
            p = _P(pth)
            if not p.is_absolute():
                if root is None:
                    reasons.append(f"相对路径无解析根：{pth}"
                                   "（须绝对路径或调用方传 base）")
                    continue
                p = root / pth
            if not p.exists():
                reasons.append(f"参照不存在：{pth}（空头引用＝无效）")
        if reasons:
            return {"ok": False, "why": "不满足长期尺条件", "reasons": reasons}
        e.spec["grade"] = "longterm"
        e.spec["designed_by"] = str(designed_by).strip()
        e.spec["std_vectors"] = sv
        # 审核意见①闭环：写完立即从 dataclass 读回自检，防凭据静默丢失
        chk = e.to_spec()
        if chk.grade_eff != "longterm" or not chk.std_vectors:
            return {"ok": False, "why": "凭据写读不一致（spec dict 与 "
                    "RulerSpec 字段断链），已拒存——请报修"}
        e.history.append({"at": _now(), "op": "regrade", "to": "longterm",
                          "designed_by": designed_by, "std_vectors": sv,
                          "auth": auth.strip()[:200]})
        return {"ok": True, "grade": "longterm",
                "designed_by": designed_by, "n_std": len(sv)}

    # ------------------------------------------------------------ 注册（五问）
    def register(self, spec: RulerSpec, name: Optional[str] = None,
                 concept: str = "", owner: str = "common",
                 frame: str = ROOT_FRAME) -> dict:
        """登记一把尺。五问任一不过即拒绝（宁缺勿滥），全程留痕。"""
        e = self.enc
        checks: Dict[str, dict] = {}
        nm = name or spec.name

        # ── R1 身份唯一（名字就是登记的主体，撞名＝两把尺共用一个身份）
        dup_id = [k for k, v in self.entries.items() if k == spec.id]
        dup_name = [v.id for v in self.entries.values() if v.name == nm]
        checks["R1_身份唯一"] = {
            "pass": not dup_id and not dup_name,
            "dup_id": dup_id, "dup_name": dup_name,
        }

        # ── R5 归属声明（两条路只能选一条，不许含糊）
        #    personal ＝"自己单独写让它自己玩自己的"⇒ **必须有独立 frame**，
        #    且 role 不许是 axis（个人尺绝不能变成通用轴，那是污染 xyz 体系）。
        auto_frame = None
        if owner == "personal" and frame == ROOT_FRAME:
            frame = f"personal:{spec.id}"
            auto_frame = frame
        if owner == "common":
            owner_ok = frame == ROOT_FRAME and spec.role in ("axis", "domain")
            why = None if owner_ok else (
                "common（登记进通用房子）必须 frame=root 且 role∈{axis,domain}；"
                f"当前 frame={frame} role={spec.role}")
        elif owner == "personal":
            owner_ok = frame != ROOT_FRAME and spec.role != "axis"
            why = None if owner_ok else (
                "personal（自己玩自己的）必须有独立 frame，且 role 不许是 axis"
                f"（个人尺不能变成通用轴）；当前 frame={frame} role={spec.role}")
        else:
            owner_ok, why = False, f"owner 非法: {owner}（应 common|personal）"
        checks["R5_归属声明"] = {"pass": owner_ok, "owner": owner,
                                 "frame": frame, "auto_frame": auto_frame,
                                 "role": spec.role, "why": why}

        # ── R2 尺本身合格（先过七问；不合格的尺不许进户籍）
        #    但 **A2 成梯不参与注册判定**：按定稿口径 A2 只影响档内细分 pos，
        #    不影响房间号 level —— 一把阶梯略不平的尺照样能正常发坐标，
        #    拿整包 ok 当门槛会把可用尺误拒（实测 A1 负荷轴就栽在 3->4 投影逆序）。
        others = [en.to_spec() for en in self.entries.values()
                  if en.frame == frame and en.id != spec.id and not en.archived]
        g = gate_accept(spec, e, others=others, axes=self.axes)
        blocking_checks = [k for k, v in g["checks"].items()
                           if not v["pass"] and k != "A2_成梯"]
        checks["R2_尺合格"] = {
            "pass": not blocking_checks and g["usable"]["level"],
            "gate_ok": g["ok"], "usable": g["usable"],
            "failed": blocking_checks,
            "degraded": [k for k, v in g["checks"].items()
                         if not v["pass"] and k == "A2_成梯"],
            "note": "A2 成梯不过 ⇒ 只降级 pos（档内细分），不拦注册",
        }

        # ── R3 意义坐标（登记这把尺在通用大房间里的位置；只记录不判定，正交是好事）
        rc = ruler_coord(spec, self.axes, e) if self.axes else {}
        checks["R3_意义坐标"] = {
            "pass": True, "ruler_coord": rc,
            "in_system_axes": [k for k, v in rc.items() if v["in_system"]],
            "note": "全空＝这把尺测的是通用体系外的新维度（正交），不是缺陷",
        }

        # ── R4 可区分性（**注册的根本理由**）
        conflicts = []
        for en in self.entries.values():
            if en.archived or en.frame != frame:
                continue
            other = en.to_spec()
            if not self._too_similar(spec, other):
                continue
            sep = self._separated_by(spec, other)
            conflicts.append({"with": en.id, "name": en.name,
                              "separated_by": sep,
                              "verdict": "可区分" if sep else "无法区分"})
        blocking = [c for c in conflicts if not c["separated_by"]]
        checks["R4_可区分"] = {
            "pass": not blocking, "similar_to": conflicts, "blocking": blocking,
            "meaning": "两把尺相似过头时，必须有通用轴（第三方参照）能分开；"
                       "分不开就拒绝登记——否则退化成 cos 检索式语义错乱",
        }

        ok = all(c["pass"] for c in checks.values())
        entry = None
        if ok:
            entry = RegistryEntry(
                id=spec.id, name=nm, concept=concept or spec.name,
                role=spec.role, owner=owner, frame=frame, spec=spec.to_json(),
                coord_id={"encoder": e.fp, "anchor": spec.fingerprint(e),
                          "origin": f"{spec.origin_mode()}:{spec.origin_fp(e)}",
                          "radius": round(spec.radius, 4), "frame": frame},
                ruler_coord=rc,
                distinguishable_by=sorted({ax for c in conflicts
                                           for ax in c["separated_by"]}),
                gate={k: {"pass": v["pass"]} for k, v in g["checks"].items()},
                created_at=_now(), frozen_at=_now(),
            )
            self.entries[spec.id] = entry
            if spec.role == "axis" and all(a.id != spec.id for a in self.axes):
                self.axes.append(spec)      # 通用轴集只在**人工登记**时变化，机器永不自动加轴

        reason = None
        if not ok:
            bits = []
            for k, v in checks.items():
                if v["pass"]:
                    continue
                if k == "R1_身份唯一":
                    bits.append(f"R1 身份重复 id={v['dup_id']} name={v['dup_name']}")
                elif k == "R2_尺合格":
                    bits.append(f"R2 尺不合格 {v['failed']}（usable={v['usable']}）")
                elif k == "R4_可区分":
                    bits.append("R4 相似过头且无通用轴可区分: "
                                + ", ".join(b["with"] for b in v["blocking"]))
                elif k == "R5_归属声明":
                    bits.append(f"R5 归属声明矛盾: {v['why']}")
            reason = "; ".join(bits)

        return {"ok": ok, "id": spec.id, "name": nm, "owner": owner, "frame": frame,
                "checks": checks,
                "entry": asdict(entry) if entry else None,
                "reason": reason}

    # ------------------------------------------------------------ 调用
    def call(self, name_or_id: str, frame: Optional[str] = None
             ) -> Optional[RegistryEntry]:
        """按**名字或概念或 id** 取出尺子（这就是"登记之后才能调用"）。"""
        for en in self.entries.values():
            if en.archived:
                continue
            if frame is not None and en.frame != frame:
                continue
            if name_or_id in (en.id, en.name, en.concept):
                return en
        return None

    def specs(self, owner: Optional[str] = None,
              frame: Optional[str] = None) -> List[RulerSpec]:
        out = []
        for en in self.entries.values():
            if en.archived:
                continue
            if owner is not None and en.owner != owner:
                continue
            if frame is not None and en.frame != frame:
                continue
            out.append(en.to_spec())
        return out

    def route(self, text: str) -> dict:
        """一条向量到来：**该参考哪些已登记的尺**（供整理／推理／熔炼调用）。

        先按通用房子给绝对坐标，再遍历已登记的 common 尺报房间号。
        **只走注册表**——没登记的尺等于不存在，向量不会去找它。
        """
        common = [en for en in self.entries.values()
                  if en.owner == "common" and en.frame == ROOT_FRAME and not en.archived]
        axes = [en.to_spec() for en in common if en.role == "axis"] or self.axes
        doms = [en.to_spec() for en in common if en.role == "domain"]
        res = address([text], axes + doms, self.enc) if (axes or doms) else None
        rec = res["records"][0] if res and res["records"] else None
        hits = []
        if rec:
            for sid, lvl in {**rec["room"], **rec["rooms"]}.items():
                if lvl is None:
                    continue
                en = self.entries.get(sid)
                ev = (rec["room_evidence"].get(sid) or rec["evidence"].get(sid) or {})
                hits.append({"id": sid, "name": en.name if en else sid,
                             "concept": en.concept if en else "",
                             "level": lvl, "distance": ev.get("distance"),
                             "call": f"reference:{sid}"})
        return {"text": text[:40], "room": rec["room"] if rec else {},
                "room_key": rec["room_key"] if rec else "-",
                "room_short": rec.get("room_short", "-") if rec else "-",
                "reference": hits,
                "registered": len(common),
                "unrouted": not hits,
                "note": "unrouted=True ＝ 通用房子接不住，该走孤儿流程（house.build_houses）"
                        if not hits else None}

    # ------------------------------------------------------------ 序列化
    def to_json(self) -> dict:
        return {"schema": SCHEMA,
                "axes": [a.id for a in self.axes],
                "rulers": [asdict(en) for en in self.entries.values()]}

    @classmethod
    def from_json(cls, data: dict, enc: Optional[Encoder] = None) -> "Registry":
        if data.get("schema") != SCHEMA:
            raise SpecError(f"注册表 schema 不符: {data.get('schema')} ≠ {SCHEMA}")
        reg = cls(enc=enc)
        for d in data.get("rulers", []):
            # 编码器身份兼容旧注册表：spec 缺 encoder_fp 时从 coord_id.encoder 回填；
            # 两处都写了却不一致，说明坐标身份自相矛盾，直接拒绝加载。
            spec_d = dict(d.get("spec") or {})
            cid = d.get("coord_id") or {}
            cenc = cid.get("encoder") if isinstance(cid, dict) else None
            senc = spec_d.get("encoder_fp")
            if cenc and senc and cenc != senc:
                raise SpecError(
                    f"尺 {d.get('id')} 的坐标身份冲突：coord_id.encoder={cenc} "
                    f"≠ spec.encoder_fp={senc}")
            if cenc and not senc:
                spec_d["encoder_fp"] = cenc
            item = dict(d)
            if spec_d:
                item["spec"] = spec_d
            reg.entries[item["id"]] = RegistryEntry(**item)
        reg.axes = [reg.entries[i].to_spec() for i in data.get("axes", [])
                    if i in reg.entries]
        return reg

    def save(self, path) -> None:
        Path(path).write_text(
            json.dumps(self.to_json(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8")

    @classmethod
    def load(cls, path, axes: Sequence[RulerSpec] = (),
             enc: Optional[Encoder] = None) -> "Registry":
        p = Path(path)
        if p.exists():
            return cls.from_json(json.loads(p.read_text(encoding="utf-8")), enc)
        return cls(axes=axes, enc=enc)
