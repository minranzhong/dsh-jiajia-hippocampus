# -*- coding: utf-8 -*-
"""encoder.py —— 编码器接口与零依赖实现（海马体 V1）

**语言层边界必须声明，不许沉默**（旧版教训）：
  `NGramEncoder` 保证：同串同向量／确定／零依赖／标点·空白·全半角·大小写不改变向量。
  `NGramEncoder` **不保证**：同义改写、繁简、语序不变
  （实测 cos 0.24 / 0.72 / 0.93——这是字符 n-gram 的上限，不是 bug）。
  要语言层鲁棒 → 换语义编码器实现同一个 `Encoder` 接口，内核一行不改。
"""
from __future__ import annotations

import hashlib
import math
import re
import unicodedata
from typing import Dict, List, Protocol, Sequence

DIM = 128
_KEEP = re.compile(r"[^0-9a-z\u4e00-\u9fff]")
_MISSING = object()


class Encoder(Protocol):
    """编码器契约：name/fp/dim 三件身份 + encode 一个动作。"""

    name: str
    fp: str
    dim: int

    def encode(self, text: str) -> List[float]:  # pragma: no cover - 协议
        ...


def normalize(text: str) -> str:
    """NFKC（全角→半角）＋小写＋只留字母数字汉字。

    这样全角 `ＡＩ`/`１２３` 不会被静默丢弃（v0.4.2 之前开源版的老毛病）。
    """
    return _KEEP.sub("", unicodedata.normalize("NFKC", text).lower())


def grams(text: str, ns: Sequence[int] = (2, 3)) -> List[str]:
    """字符 n-gram；短串退化为整串（保证空文本→空列表、单字→单元素）。"""
    s = normalize(text)
    out: List[str] = []
    for n in ns:
        if len(s) >= n:
            out.extend(s[i:i + n] for i in range(len(s) - n + 1))
    if not out and s:
        out = [s]
    return out


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    """余弦；维度不等必须炸（混用向量源＝坐标无效，不许 zip 静默截断）。"""
    if len(a) != len(b):
        raise ValueError(f"vector dim mismatch: {len(a)} vs {len(b)}")
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    if na <= 1e-12 or nb <= 1e-12:
        return 0.0
    return sum(x * y for x, y in zip(a, b)) / (na * nb)


class NGramEncoder:
    """零依赖字符 n-gram 编码器：带符号哈希桶 + L2 归一。"""

    name = "ngram"

    def __init__(self, dim: int = DIM) -> None:
        if dim <= 0:
            raise ValueError("dim must be positive")
        self.dim = dim
        self.fp = f"ngram{dim}-v1"

    def encode(self, text: str) -> List[float]:
        vec = [0.0] * self.dim
        for g in grams(text):
            h = hashlib.sha1(g.encode("utf-8")).digest()
            idx = int.from_bytes(h[:4], "big") % self.dim
            vec[idx] += 1.0 if h[4] & 1 else -1.0
        n = math.sqrt(sum(x * x for x in vec))
        return [x / n for x in vec] if n > 1e-12 else vec


def _fullwidth(text: str) -> str:
    return "".join(chr(ord(c) + 0xFEE0) if 0x21 <= ord(c) <= 0x7E else c for c in text)


INVARIANTS: Dict[str, object] = {
    "punct": lambda t: "，".join(t) + "。！？；",
    "space": lambda t: " ".join(t),
    "width": _fullwidth,
    "case": lambda t: t.upper(),
}
"""**必须**不改变向量的四种变换。漏一个即语言层声明撒谎。"""


def invariance(text: str, enc: Encoder | None = None) -> Dict[str, float]:
    """不变式自检：返回 {变换名: cos}，正确实现下应恒为 1.0。"""
    e = enc or NGramEncoder()
    base = e.encode(text)
    return {k: round(cosine(base, e.encode(fn(text))), 6)  # type: ignore[operator]
            for k, fn in INVARIANTS.items()}
