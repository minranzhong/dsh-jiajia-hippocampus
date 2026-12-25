# -*- coding: utf-8 -*-
"""encoder_router.py — 编码器真路由（坐标读数的磁头选择）。

每一把冻结的尺在 `encoder_fp`（或注册表 `coord_id.encoder`）里声明自己住在哪个
坐标系。读数时必须用同一坐标系编码，不能用 28 维语义磁头去读 128 维 n-gram 原点
（或反之）：那会产生维度错配，或在更隐蔽的情况下把本该入住的条目误判为门外。

对外两种模式：
  · auto（默认）：逐尺读取声明的坐标系并选磁头。未冻结、未声明坐标系的相对尺
    沿用历史默认 NGramEncoder。
  · 显式指定：`--encoder ngram` / `--encoder semtable` / `--encoder corpsem:<词表.json>`。
    显式选择与尺已声明的坐标系不一致时直接拒绝，不做静默降级。
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Optional

from .encoder import NGramEncoder


class EncoderRouteError(ValueError):
    """编码器路由失败（未知磁头、声明与请求不一致、缺少语义词表等）。"""


_ALIASES = {
    "ngram": "ngram", "ngram128": "ngram", "ngram128-v1": "ngram",
    "sem": "sem", "semtable": "sem", "semtable-v1-28d": "sem",
    "builtin-sem": "sem", "builtin-sem-28d": "sem",
}


def build_encoder(requested: str):
    """按名字构造编码器。只构造显式请求的磁头。"""
    raw = str(requested or "").strip()
    low = raw.lower()
    if low in _ALIASES:
        kind = _ALIASES[low]
        if kind == "ngram":
            return NGramEncoder()
        from .semtable import BuiltinSemEncoder
        return BuiltinSemEncoder()
    if low.startswith("corpsem:") or low.startswith("corpsem="):
        return _corpsem(raw.split(":", 1)[1] if ":" in raw else raw.split("=", 1)[1])
    if low in ("corpsem", "corpus-semantic", "corpus"):
        path = os.environ.get("HIPPO_CORPUS_VECTOR", "").strip()
        if not path:
            raise EncoderRouteError(
                "corpsem 需要语义词表路径：用 --encoder corpsem:<词表.json>，"
                "或设置环境变量 HIPPO_CORPUS_VECTOR")
        return _corpsem(path)
    raise EncoderRouteError(
        f"未知编码器『{raw}』；可用：auto / ngram / semtable / corpsem:<词表.json>")


def _corpsem(path: str):
    p = Path(path)
    if not p.is_file():
        raise EncoderRouteError(f"corpsem 词表文件不存在：{path}")
    from .replay import CorpusSemanticEncoder
    enc = CorpusSemanticEncoder(p)
    if enc.dim <= 0:
        raise EncoderRouteError(f"corpsem 词表为空或无有效向量：{path}")
    return enc


def _from_fp(fp: str):
    """按冻结指纹恢复编码器。指纹不匹配宁可报错，不拿错磁头硬读。"""
    if fp.startswith("ngram"):
        m = re.match(r"ngram(\d+)-v1$", fp)
        if m:
            return NGramEncoder(dim=int(m.group(1)))
    if fp.startswith("semtable"):
        from .semtable import BuiltinSemEncoder
        enc = BuiltinSemEncoder()
        if enc.fp == fp:
            return enc
        raise EncoderRouteError(
            f"尺声明编码器 {fp}，但当前包内语义编码器指纹为 {enc.fp}；"
            "向量空间不一致，拒绝用不同词表的磁头读取")
    if fp.startswith("corpsem"):
        path = os.environ.get("HIPPO_CORPUS_VECTOR", "").strip()
        if not path:
            raise EncoderRouteError(
                f"尺声明编码器 {fp}；请设置 HIPPO_CORPUS_VECTOR 指向对应语义词表")
        enc = _corpsem(path)
        if enc.fp == fp:
            return enc
        raise EncoderRouteError(
            f"尺声明编码器 {fp}，但 HIPPO_CORPUS_VECTOR 指向的编码器指纹为 {enc.fp}")
    raise EncoderRouteError(f"无法根据指纹构造编码器：{fp}")


def declared_encoder_fp(spec) -> Optional[str]:
    """尺声明的坐标系指纹：优先 encoder_fp；仅有冻结原点时按维度识别内置磁头。"""
    fp = getattr(spec, "encoder_fp", None)
    if fp:
        return str(fp)
    origin = getattr(spec, "origin", None)
    if origin:
        if len(origin) == 128:
            return "ngram128-v1"
        if len(origin) == 28:
            from .semtable import BuiltinSemEncoder
            return BuiltinSemEncoder().fp
    return None


class EncoderRouter:
    """逐尺路由：同一进程里可同时服务不同坐标系的尺。"""

    def __init__(self, requested: str = "auto"):
        self.requested = str(requested or "auto").strip() or "auto"
        self._forced = None if self.requested.lower() == "auto" \
            else build_encoder(self.requested)
        self._cache: dict = {}

    def for_spec(self, spec):
        fp = declared_encoder_fp(spec)
        key = fp or "<default-ngram128-v1>"
        if self._forced is not None:
            if fp and fp != self._forced.fp:
                raise EncoderRouteError(
                    f"尺 {getattr(spec, 'id', '?')} 的坐标系是 {fp}，"
                    f"不能改用 {self._forced.fp} 读数（已拒绝跨宇宙混读）")
            origin = getattr(spec, "origin", None)
            if origin is not None and len(origin) != self._forced.dim:
                raise EncoderRouteError(
                    f"尺 {getattr(spec, 'id', '?')} 的冻结原点 {len(origin)} 维，"
                    f"编码器 {self._forced.fp} 输出 {self._forced.dim} 维，不可混读")
            return self._forced
        if key not in self._cache:
            if fp:
                self._cache[key] = _from_fp(fp)
            else:
                # 未冻结、未声明坐标系的相对尺：保持历史默认 NGram。
                self._cache[key] = NGramEncoder()
        return self._cache[key]


def encoder_for(enc, spec):
    """把 None / EncoderRouter / 具体编码器 统一成可读这把尺的编码器。"""
    if enc is None:
        return EncoderRouter("auto").for_spec(spec)
    if hasattr(enc, "for_spec") and callable(enc.for_spec):
        return enc.for_spec(spec)
    return enc
