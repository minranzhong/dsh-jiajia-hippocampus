# -*- coding: utf-8 -*-
"""spec.py —— 尺的定义（冻结三件：锚集 / 刻度 / 原点）＋ 三种角色

设计依据两条硬纪律，都落在这个文件里：

1. **三角色**（`role`）：
   - `axis`     **通用尺**（像 xyz 的几根轴）：少、正交、**由人钦定且冻结**。
                它是**给尺子住的坐标系**——用来定位"每把尺是什么意义的尺"，
                **不许被自动扩张**（否则无关轴越插越多，向量会失去真正方向）。
   - `domain`   **专用尺**：挂在通用体系下的走廊，多而并行，暴力遍历、切分逻辑单元、吸附整理。
   - `derived`  **衍生尺（局部尺）**：为无处安放的孤儿另造的新房子。
                它给的坐标**只是这把尺自己的绝对坐标**（配冻结原点＝父坐标），
                **不属于通用 xyz 体系**，不得与通用轴读数混算、更不得提升为 axis。

   轴先定容器坐标，域尺再遍历吸附——顺序不可颠倒；衍生尺只在自己的 frame 内有效。

2. **距离一刀切**（`radius`）：
   只有一个可调参数 `radius`（吸附半径，默认 sin45°）。
   判定写成 `distance(=sin) <= radius` —— **距离判定只走 sin 通道**，
   `cos` 只作方向记录、不进判定，避免"距离混进 cos"干扰推理。
   `floor`（cos 阈值）不再是独立参数，由 radius 派生：`floor = √(1−radius²)`。
   一个事实只在一个字段上说话，不许出现两套阈值各自为政。
"""
from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

from .encoder import Encoder, NGramEncoder, cosine

SIN45 = math.sin(math.radians(45.0))      # 0.7071… 吸附半径默认值
COS45 = math.cos(math.radians(45.0))
COS_BLUR = 0.03                            # 45° 守带（仅用于 band 展示，不参与判定）

ROLES = ("axis", "domain", "derived")


# 场景前缀表（12-11 项目约定）：非记忆场景必带前缀，无前缀＝记忆场景
SCENE_PREFIX = {"memory": "", "文学": "LIT", "编程": "PRG"}


def scene_of(ruler_id: str, declared: str = "memory") -> str:
    """按 id 前缀反推场景（前缀是硬规矩，declared 只作对照）。"""
    for sc, pre in SCENE_PREFIX.items():
        if pre and ruler_id.startswith(pre + "-"):
            return sc
    return "memory"


class SpecError(ValueError):
    """尺定义不成立（形体问题），构造期就炸，不留到读数时才发现。"""


@dataclass
class RulerSpec:
    id: str
    name: str
    kind: str = "degree"                                   # degree | category
    role: str = "domain"   # axis（通用尺·给尺子住的坐标系）| domain（专用尺）| derived（局部尺·新房子）
    anchors: Dict[int, str] = field(default_factory=dict)
    ticks: Dict[int, float] = field(default_factory=dict)
    origin: Optional[List[float]] = None                   # 冻结原点
    radius: float = SIN45                                  # 吸附半径（距离硬阈值，一刀切）
    anchor_fp: Optional[str] = None
    encoder_fp: Optional[str] = None
    # 尺身份（项目约定（12-11）档）：axis（通用尺，永不晋升永不降级）|
    # longterm（长期专用尺：须大模型认真设计＋标准向量/向量库参照）|
    # temporary（临时尺：小模型/海马体/大模型临时写，默认可弃）
    grade: str = ""
    designed_by: str = ""          # 长期尺必填：设计者与时刻签名
    std_vectors: list = field(default_factory=list)  # 长期尺必填：标准向量库参照路径
    # 场景（项目约定（12-11））：非记忆场景的尺必须带场景前缀，防情景打架
    # （文学情景与做事情景各量各的）；无前缀＝默认记忆场景
    scene: str = "memory"

    # ---------------------------------------------------------------- 派生
    @property
    def grade_eff(self) -> str:
        """生效身份：role=axis 恒为通用（grade 字段对它无效）；
        其余未显式定级＝临时尺。"""
        if self.role == "axis":
            return "axis"
        return self.grade if self.grade in ("longterm", "temporary") \
            else "temporary"

    @property
    def grade_cn(self) -> str:
        return {"axis": "通用", "longterm": "长期",
                "temporary": "临时"}[self.grade_eff]
    @property
    def floor(self) -> float:
        """cos 资格阈值，由 radius 派生（不独立可调）。仅作方向参考与展示。"""
        return math.sqrt(max(0.0, 1.0 - self.radius ** 2))

    # ---------------------------------------------------------------- 基本
    def levels(self) -> List[int]:
        return sorted(self.anchors)

    def scale(self) -> Dict[int, float]:
        if self.ticks:
            return {lvl: float(self.ticks.get(lvl, lvl)) for lvl in self.levels()}
        return {lvl: float(lvl) for lvl in self.levels()}

    def anchor_vectors(self, enc: Encoder) -> Dict[int, tuple]:
        return {lvl: tuple(enc.encode(self.anchors[lvl])) for lvl in self.levels()}

    def validate(self) -> List[str]:
        bad: List[str] = []
        lv = self.levels()
        if not self.id:
            bad.append("id 为空")
        if self.kind not in ("degree", "category"):
            bad.append(f"kind 非法: {self.kind}")
        if self.role not in ROLES:
            bad.append(f"role 非法: {self.role}（应 axis|domain|derived）")
        if self.role == "axis" and self.grade not in ("", "axis"):
            bad.append("通用尺身份由 role 锁定，grade 不许另立"
                       f"（当前 grade={self.grade}）")
        if self.grade and self.grade not in ("axis", "longterm",
                                             "temporary"):
            bad.append(f"grade 非法: {self.grade}"
                       "（应 longterm|temporary；axis 由 role 自动）")
        if len(lv) < 2:
            bad.append(f"锚档少于 2 档（当前 {len(lv)}）——尺没有形体")
        if any(not str(self.anchors[lvl]).strip() for lvl in lv):
            bad.append("存在空锚句")
        # 长度守卫（12-11 作者"房间装不下"病灶实测定档）：28 维均值编码
        # 在 22 字处语义断崖（cos 1.0→0.35），无关长句塌缩互似 0.89——
        # 锚句超长/极差过大＝稀释塌缩与 A2/A6 假乱的共同根因。
        # 适用＝非记忆场景（sem/embed 空间新建尺）；记忆场景 18 轴冻结于
        # ngram 字面空间（千轮实证稳定），新纪律不追溯作废冻结区。
        _ls = [len(str(self.anchors[k]).strip()) for k in lv]
        if (self.scene or "memory") != "memory" and _ls:
            if max(_ls) > 22:
                bad.append(f"锚句最长 {max(_ls)} 字 >22——语义稀释断崖（实测）")
            if (max(_ls) - min(_ls)) > 6:
                bad.append(f"锚句长度极差 {max(_ls) - min(_ls)} >6——长短不一"
                           "致投影梯度乱（A2 逆序根因），建尺三纪律之一")
        if not (0.0 < self.radius < 1.0):
            bad.append(f"radius 越界: {self.radius}（须 0<r<1）")
        if self.origin is not None and not self.origin:
            bad.append("origin 给了空向量")
        if self.ticks and set(self.ticks) != set(lv):
            bad.append(f"刻度档位与锚档位不一致: {sorted(self.ticks)} vs {lv}")
        # 场景前缀机检（12-11 项目约定：文学情景与做事情景不许打架，
        # 非记忆场景必带场景前缀；无前缀＝默认记忆场景）
        sc = self.scene or "memory"
        if sc != "memory":
            pre = SCENE_PREFIX.get(sc)
            if pre is None:
                bad.append(f"未知场景: {sc}（在册: "
                           f"{'/'.join(k for k in SCENE_PREFIX if k)}）")
            elif pre and not self.id.startswith(pre + "-"):
                bad.append(f"场景「{sc}」的尺 id 必须带 {pre}- 前缀"
                           f"（当前 id={self.id}——情景打架防线）")
        else:
            for s2, pre in SCENE_PREFIX.items():
                if pre and self.id.startswith(pre + "-"):
                    bad.append(f"id 带 {pre}- 场景前缀却声明记忆场景"
                               f"——前缀与 scene 必须一致（{self.id}）")
        return bad

    # ---------------------------------------------------------------- 指纹
    def fingerprint(self, enc: Optional[Encoder] = None) -> str:
        e = enc or NGramEncoder()
        h = hashlib.sha1()
        h.update(f"enc:{e.fp}\x1e".encode("utf-8"))
        for lvl in self.levels():
            h.update(f"{lvl}\x1f{self.anchors[lvl]}\x1f".encode("utf-8"))
            h.update(",".join(f"{x:.6f}" for x in e.encode(self.anchors[lvl]))
                     .encode("utf-8"))
            h.update(b"\x1e")
        if self.origin is not None:
            h.update(b"origin|frozen|")
            h.update(",".join(f"{float(x):.6f}" for x in self.origin).encode("utf-8"))
        else:
            h.update(b"origin|relative")
        return h.hexdigest()[:16]

    def origin_fp(self, enc: Optional[Encoder] = None) -> str:
        if self.origin is not None:
            body = "frozen|" + ",".join(f"{float(x):.6f}" for x in self.origin)
        else:
            e = enc or NGramEncoder()
            ref = self.anchor_vectors(e)
            lv = self.levels()
            dim = len(ref[lv[0]])
            mean = [sum(ref[l][d] for l in lv) / len(lv) for d in range(dim)]
            body = "relative|" + ",".join(f"{x:.6f}" for x in mean)
        return hashlib.sha1(body.encode("utf-8")).hexdigest()[:12]

    def axis(self, enc: Optional[Encoder] = None) -> Optional[List[float]]:
        e = enc or NGramEncoder()
        ref = self.anchor_vectors(e)
        lv = self.levels()
        lo, hi = ref[lv[0]], ref[lv[-1]]
        ax = [h - l for h, l in zip(hi, lo)]
        n = math.sqrt(sum(x * x for x in ax))
        return [x / n for x in ax] if n > 1e-12 else None

    def center(self, enc: Optional[Encoder] = None) -> Optional[List[float]]:
        if self.origin is not None:
            return [float(x) for x in self.origin]
        e = enc or NGramEncoder()
        ref = self.anchor_vectors(e)
        lv = self.levels()
        dim = len(ref[lv[0]])
        return [sum(ref[l][d] for l in lv) / len(lv) for d in range(dim)]

    def origin_mode(self) -> str:
        return "frozen" if self.origin is not None else "relative"

    # ---------------------------------------------------------------- 序列化
    def to_json(self) -> dict:
        out = {
            "id": self.id, "name": self.name, "kind": self.kind, "role": self.role,
            "anchors": {str(k): v for k, v in sorted(self.anchors.items())},
            "radius": round(self.radius, 6),
        }
        if self.ticks:
            out["ticks"] = {str(k): v for k, v in sorted(self.ticks.items())}
        if self.origin is not None:
            out["origin"] = [round(float(x), 6) for x in self.origin]
        if self.anchor_fp:
            out["anchor_fp"] = self.anchor_fp
        if self.encoder_fp:
            out["encoder_fp"] = self.encoder_fp
        if self.scene and self.scene != "memory":
            out["scene"] = self.scene
        if self.grade:
            out["grade"] = self.grade
        if self.designed_by:
            out["designed_by"] = self.designed_by
        if self.std_vectors:
            out["std_vectors"] = list(self.std_vectors)
        return out

    @classmethod
    def from_json(cls, data: dict) -> "RulerSpec":
        anchors = {int(k): str(v) for k, v in (data.get("anchors") or {}).items()}
        ticks = {int(k): float(v) for k, v in (data.get("ticks") or {}).items()}
        if "radius" in data:
            radius = float(data["radius"])
        elif "floor" in data:      # 兼容旧 spec：cos 阈值 → 距离半径
            f = float(data["floor"])
            radius = math.sqrt(max(0.0, 1.0 - f ** 2))
        else:
            radius = SIN45
        spec = cls(
            id=str(data.get("id") or data.get("name") or ""),
            name=str(data.get("name", data.get("id", ""))),
            kind=str(data.get("kind", "degree")), role=str(data.get("role", "domain")),
            anchors=anchors, ticks=ticks,
            origin=[float(x) for x in data["origin"]] if data.get("origin") else None,
            radius=radius,
            anchor_fp=data.get("anchor_fp"), encoder_fp=data.get("encoder_fp"),
            grade=str(data.get("grade", "")),
            designed_by=str(data.get("designed_by", "")),
            std_vectors=list(data.get("std_vectors", [])),
            scene=str(data.get("scene", "memory")),
        )
        bad = spec.validate()
        if bad:
            raise SpecError("; ".join(bad))
        return spec


def nearest(spec: RulerSpec, vec: Sequence[float],
            enc: Optional[Encoder] = None) -> tuple:
    """最近锚（吸附点）。返回 (level, cos, sin=距离)。"""
    e = enc or NGramEncoder()
    ref = spec.anchor_vectors(e)
    best, best_c = None, -2.0
    for lvl in spec.levels():
        c = cosine(vec, ref[lvl])
        if c > best_c:
            best, best_c = lvl, c
    return best, best_c, math.sqrt(max(0.0, 1.0 - best_c ** 2))
