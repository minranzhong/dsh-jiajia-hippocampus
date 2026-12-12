r"""micro.py —— 小模型层：0.5B 高维分类器（深度整理才点亮）。

能量分配三纪律（对应生物脑省电策略：低功耗常驻，高功耗按需）：
  ① **节能门**：普通整理纯代码完成，绝不点亮模型；深度整理
     （码含 ORG:4/5 或存在高维候选方法）才进本层；
  ② **质量闸**：小模型偶尔输出提示词残渣或裸码——格式过但内容空
     一律拒收，垃圾不进候选（实证：偷懒输出真实存在）；
  ③ **升级不写回**：全源不可用／没把握／格式不合格 → escalate 包
     （文本＋码＋方法名）只传话给中/大模型——是消息，不是库写。
     本地模型与云端大模型两套逻辑正交并行。

模型源不硬编码：统一走 modelrouter（内置打底＋目录注册外源＋
失败换源＋via 追溯）。产物永远是候选（writable=False）。
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Optional

from .modelrouter import ModelRouter, OllamaMicro

DEEP_CODES = ("ORG:4", "ORG:5", "ORG_ACT:4", "ORG_ACT:5")


def default_router(models_dir=None) -> ModelRouter:
    """零配置保底：models/ 目录有注册就走目录，没有就内置 ollama 一条。"""
    if models_dir and Path(models_dir).is_dir():
        r = ModelRouter.from_dir(models_dir)
        if r.sources:
            return r
    return ModelRouter([OllamaMicro("builtin_ollama_05b", "qwen2.5:0.5b")])


def is_deep(code: str, candidates: Optional[list] = None) -> bool:
    """深度整理判据：码带规矩级/原理级档，或 highdim 已有候选方法。
    普通整理不点亮模型——这是门，不是建议。"""
    return any(c in code for c in DEEP_CODES) or bool(candidates)


def micro_available(models_dir=None) -> bool:
    return default_router(models_dir).pick() is not None


def _prompt(text: str, code: str, methods: list) -> str:
    steps = methods[0]["steps"] if methods else ["判断这段话属于哪类整理",
                                                 "给出稳定短码"]
    return (
        "你是记忆整理分类器。只做分类，不推理、不发挥。\n"
        f"待整理句：{text}\n当前读数码：{code}\n"
        "按以下方法步骤给出结果：\n"
        + "\n".join(f"{i + 1}. {s}" for i, s in enumerate(steps))
        + "\n只输出一行 JSON，格式："
          '{"class":"两个字以上的具体类别名","code":"字母:档位"（必须含冒号，如 P:5）,'
          '"conf":0.0到1.0,"unsure":true或false}'
          '；没把握就 unsure:true。class 不许写"分类"这种空词。'
    )


def _parse(raw: str) -> Optional[dict]:
    m = re.search(r"\{.*\}", raw or "", re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except ValueError:
        return None
    if not isinstance(d.get("class"), str) or not isinstance(d.get("code"), str):
        return None
    # 质量闸（实证发现：0.5B 会偷懒回"分类"这种提示词残渣、码给裸"5"）——
    # 格式过但内容空＝不合格，走升级路径，垃圾不进候选
    cls = d["class"].strip()
    if (len(cls) < 2 or cls in ("分类", "类别", "类别名", "class")
            or ":" not in d["code"]):
        return None
    return d


def micro_organize(text: str, code: str, methods: Optional[list] = None,
                   router: Optional[ModelRouter] = None,
                   models_dir=None, timeout_s: float = 60.0) -> dict:
    """深度整理入口：路由选源推理 → 质量闸 → 候选；任何一环不行就升级传话。"""
    methods = methods or []
    if not is_deep(code, methods):
        return {"used": False, "tier": "normal",
                "reason": "普通整理不点亮模型（节能门）——18 轴分类＋词典环已够",
                "writable": False}
    r = router or default_router(models_dir)
    sid, raw = r.infer(_prompt(text, code, methods), timeout_s=timeout_s)
    if sid is None:
        return {"used": False, "tier": "escalate",
                "ask": {"text": text, "code": code,
                        "methods": [m["name"] for m in methods]},
                "router_status": r.status(),
                "reason": "全部模型源不可用（内置＋已注册外部）——直接输出给"
                          "中/大模型：只传话，不落库不写回",
                "writable": False}
    d = _parse(raw)
    if d is None or d.get("unsure") or float(d.get("conf") or 0) < 0.5:
        return {"used": True, "tier": "escalate", "via": sid,
                "micro_raw": (raw or "")[:120],
                "ask": {"text": text, "code": code,
                        "methods": [m["name"] for m in methods]},
                "reason": "0.5B 没把握/不合格式——请教中/大模型：直接输出，不写回",
                "writable": False}
    return {"used": True, "tier": "micro_done", "via": sid,
            "class": d["class"], "micro_code": d["code"], "conf": d["conf"],
            "note": "深度整理由模型路由完成（内置/外部注册源自动选）；产物是候选",
            "writable": False}
