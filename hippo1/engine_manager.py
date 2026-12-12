r"""engine_manager.py —— 引擎管理器（第二十六层·服务管理层）

把 ngram 向量引擎 / sem 语义引擎 / 0.5B 判定引擎从"散类"升为
"被管理的对象"：注册、健康检查、按任务选擎、降级策略、状态上报。
纯 stdlib；判定引擎注入式（内核零 spawn，进程归调用方）。
"""
from __future__ import annotations

import time
from typing import Callable, Dict, Optional


class EngineManager:
    """三引擎的统一生命周期管理。

    用法：
        em = EngineManager()
        em.register("ngram", NGramEncoder())
        em.register("sem", BuiltinSemEncoder())
        em.register("judge", ollama_ask_callable, kind="judge")
        em.health()                 # 各引擎在线/指纹/最近使用
        em.encode("文本")           # 双引擎编码（缺哪个报哪个）
        em.judge("话A", "话B")      # 0.5B 单字判定；缺席→(None,"未裁")
    """

    def __init__(self):
        self._e: Dict[str, dict] = {}

    def register(self, name: str, engine, kind: str = "encode") -> bool:
        if kind == "encode" and not (hasattr(engine, "encode")
                                     and hasattr(engine, "fp")):
            return False          # 不是编码引擎，拒收不装收
        self._e[name] = {"engine": engine, "kind": kind,
                         "since": time.strftime("%F %T"), "last": None,
                         "uses": 0}
        return True

    def unregister(self, name: str) -> bool:
        return self._e.pop(name, None) is not None

    def get(self, name: str):
        rec = self._e.get(name)
        if rec:
            rec["last"] = time.strftime("%F %T")
            rec["uses"] += 1
            return rec["engine"]
        return None

    def health(self) -> dict:
        out = {}
        for n, rec in self._e.items():
            e = rec["engine"]
            out[n] = {"kind": rec["kind"],
                      "fp": getattr(e, "fp", "callable"),
                      "alive": self._probe(n),
                      "uses": rec["uses"], "last": rec["last"]}
        return out

    def _probe(self, name: str) -> bool:
        rec = self._e[name]
        try:
            if rec["kind"] == "judge":
                r = rec["engine"]("自检：1+1=2 吗？只答一个字")
                return isinstance(r, str) and len(r.strip()) <= 4
            rec["engine"].encode("检")
            return True
        except Exception:
            return False

    # ── 面向任务的选擎（降级链内置）────────────────────
    def encode(self, text: str) -> dict:
        """双引擎编码；缺哪个诚实报哪个（不静默半盲）。"""
        r = {}
        for want in ("ngram", "sem"):
            e = self.get(want)
            r[want] = list(e.encode(text)) if e is not None else None
            if e is None:
                r[want + "_missing"] = True
        return r

    def judge(self, a: str, b: str,
              prompt_tpl: Optional[str] = None) -> tuple:
        """0.5B 灰区判定。校准体 prompt（工程件，禁开放式）。
        返回 (verdict|None, 状态)。缺席/超时→(None,"未裁")。"""
        j = self.get("judge")
        if j is None:
            return None, "未裁(引擎缺)"
        tpl = prompt_tpl or ("判断两句话是否说同一件事。只回答一个字。\n"
                             "话A：{a}\n话B：{b}\n回答（是/否）：")
        try:
            r = str(j(tpl.format(a=a, b=b))).strip()
            return ("是" if r.startswith("是") else
                    "否" if r.startswith("否") else None), "已裁"
        except Exception as e:
            return None, f"未裁({type(e).__name__})"

    def status_text(self) -> str:
        h = self.health()
        return "\n".join(f"  {n}: {v['kind']} · fp={v['fp']} · "
                         f"{'🟢在线' if v['alive'] else '🔴不可用'} · "
                         f"用{v['uses']}次" for n, v in h.items()
                         ) or "  （无引擎注册）"
