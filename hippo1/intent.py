r"""intent.py —— 第十九层·意图文件（后台佳佳的自主调用胶囊）

纪律（主人定纲）：
  · 把佳佳想要的思维先喂进去，整理成**意图文件**——后台调用带着它干活；
  · **缓存结构**：稳定前缀（教义＋任务）在前，动态尾部（当前情况）在后——
    前缀逐字不变＝云端 prompt cache 恒命中，不被意图路由打断浪费钱；
  · **重锚节奏**：每 every 次调用刷新一次"当前情况"注入——帮后台佳佳
    思考、纠正、补全，但绝不动前缀。

用法：
    it = build_intent(doctrine, task)          # 前缀一次成文（之后只读）
    it.with_state("已判 12/83，下一步族 X")     # 动态尾，随便换
    run(it, caller, every=10, items=...)       # 骨架：每10次重注状态
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Callable, List


def _fp(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()[:12]


def build_intent(doctrine: str, task: str) -> dict:
    """前缀＝教义＋任务，一次成文后逐字不改（缓存命中的根）。
    归属明示：前缀进 cache；state/items/本项输入 全在动态区，永不进前缀。"""
    prefix = f"# 教义（恒定）\n{doctrine.strip()}\n\n# 任务（恒定）\n{task.strip()}\n"
    return {"prefix": prefix, "prefix_fp": _fp(prefix), "state": "",
            "calls_since_anchor": 0, "items_source": "", "items_fp": None}


def prompt_for(intent: dict, state: str = "") -> str:
    """完整 prompt：前缀不动，只换动态尾。"""
    st = state if state else intent.get("state", "")
    return intent["prefix"] + "\n# 当前情况（每次刷新）\n" + st + "\n"


def make_router_caller(router, default: str = ""):
    """F 闭环：ModelRouter.infer 返回 (source_id, text) 二元组——
    适配器随契约走（intent 定义 caller 契约，补全也归 intent）。"""
    def caller(prompt: str) -> str:
        _sid, txt = router.infer(prompt)
        return txt or default
    return caller


def refresh_items(intent: dict, source: Path = None) -> List[str]:
    """items 不烤进意图文件（快照必陈旧）——只存出处，每次锚点现读。"""
    from . import suspects as SUS
    src = Path(source) if source else \
        Path(intent.get("items_source") or SUS.DEFAULT_LIB)
    try:
        data = json.loads(src.read_text(encoding="utf-8"))
        heads = [s["head"] for s in data.get("suspects", [])]
    except Exception:
        heads = []
    intent["items_fp"] = _fp("|".join(heads))
    return heads


def run(intent: dict, caller: Callable[[str], str],
        items: List = None, every: int = 10,
        log_path: Path = None) -> List[dict]:
    """调用骨架：每 every 项重注一次当前情况（前缀不变＝缓存不破）。
    items 缺省＝每次重锚现读隔离区（活账），不存快照。"""
    results = []
    if items is None:
        items = refresh_items(intent)
    for i, item in enumerate(items):
        anchored = i % every == 0
        if anchored:
            items = refresh_items(intent) if i else items
            intent["state"] = (f"进度 {i}/{len(items)}。当前处理项：{item}")
        intent["calls_since_anchor"] = 0 if anchored \
            else intent.get("calls_since_anchor", 0) + 1
        p = prompt_for(intent) + f"\n# 本项输入\n{item}\n"
        ans = caller(p)
        results.append({"item": item, "answer": ans,
                        "prefix_fp": intent["prefix_fp"],
                        "anchored": anchored})
    if log_path:
        log_path.write_text(json.dumps(results, ensure_ascii=False,
                                       indent=1), encoding="utf-8")
    return results


def write_intent_file(intent: dict, path: Path) -> Path:
    path.write_text(json.dumps(intent, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    return path
