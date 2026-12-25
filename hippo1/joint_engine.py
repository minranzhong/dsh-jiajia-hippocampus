# -*- coding: utf-8 -*-
"""joint_engine.py — 联合推理执行器（深度整理引擎路由的真正落点）。

`深度整理/indefinite_integral_structure.cjs` 给每个条目写出 `engine_route`
标签，但那只是路由建议，不是推理。本模块读取这些标签，把任务真正提交给
一个用户配置的 OpenAI 兼容 Chat Completions 后端，逐条收集候选推理。

边界：
  · 不随包提供模型、密钥或额度；未配置后端时明确返回不可用（退出码 2），
    不伪造推理结果。
  · 结果是模型产出的候选，不是已证实事实；落盘为独立报告，不写回源仓，
    是否采纳由人复核。
  · 配置来自环境变量或参数：
      HIPPO_JOINT_BASE_URL  例如 https://api.deepseek.com/v1 或 http://127.0.0.1:11434/v1
      HIPPO_JOINT_API_KEY   本地服务可留空；只从环境读取，不写入报告
      HIPPO_JOINT_MODEL     后端模型名
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional

SCHEMA = "hippo1-joint-reasoning/1.0"

ENGINE_PROFILES: Dict[str, dict] = {
    "math-principles": {
        "label": "数理原理",
        "system": ("你是联合推理引擎的「数理原理」通道。只基于给定条目，检查其中的"
                   "因果链、量纲、守恒与边界条件，提出可被原文支撑的候选推论。"
                   "事实、推论与不确定之处必须分开写；原文没有的数字或结论不要补。"
                   "用中文回答，最多 3 条要点。"),
    },
    "numerical-semantic": {
        "label": "数值语义",
        "system": ("你是联合推理引擎的「数值语义」通道。检查给定条目中的数字、单位、"
                   "比例与阈值是否自洽，指出可能的误读。只依据给定原文；缺少数据时"
                   "明确说不确定。用中文回答，最多 3 条要点。"),
    },
    "programmer-common-sense": {
        "label": "编程常识",
        "system": ("你是联合推理引擎的「编程常识」通道。只基于给定条目，从软件工程与"
                   "系统机制角度提出候选解释或待验证推论。不要把推测写成事实。"
                   "用中文回答，最多 3 条要点。"),
    },
    "model-reasoning": {
        "label": "通用推理",
        "system": ("你是联合推理引擎的「通用推理」通道。只基于给定条目做审慎推理，"
                   "区分原文陈述与你的推论，列出关键前提与不确定之处；不要编造"
                   "原文没有的事实。用中文回答，最多 3 条要点。"),
    },
}

_DEFAULT_PROFILE = {
    "label": "通用推理",
    "system": ("你是联合推理引擎的一个推理通道。只基于给定条目提出候选推论，"
               "区分事实与推测，不编造原文没有的信息。用中文回答，最多 3 条要点。"),
}


class JointEngineError(RuntimeError):
    pass


def _as_engines(value) -> List[str]:
    if isinstance(value, str):
        return [value] if value.strip() else []
    if isinstance(value, list):
        return [str(x) for x in value if str(x).strip()]
    return []


def collect_tasks(store: dict, include_cross: bool = True,
                  only_engines: Optional[List[str]] = None) -> List[dict]:
    """从结构化仓收集实际待推理任务（条目路由 + 可选的跨条目路由）。"""
    items = store.get("items") or {}
    only = set(only_engines or [])
    tasks: List[dict] = []
    for addr, item in items.items():
        if not isinstance(item, dict):
            continue
        engines = _as_engines(item.get("engine_route"))
        if not engines:
            continue
        text = str(item.get("text") or addr)
        for eng in engines:
            if only and eng not in only:
                continue
            tasks.append({"kind": "item", "address": str(addr), "engine": eng,
                          "text": text, "reason": "条目引擎路由"})
    if include_cross:
        for c in store.get("engine_cross_routes") or []:
            if not isinstance(c, dict):
                continue
            eng = str(c.get("engine") or "model-reasoning")
            if only and eng not in only:
                continue
            src, dst = str(c.get("from") or ""), str(c.get("to") or "")
            a = items.get(src) if isinstance(items, dict) else None
            b = items.get(dst) if isinstance(items, dict) else None
            ta = str(a.get("text") or src) if isinstance(a, dict) else src
            tb = str(b.get("text") or dst) if isinstance(b, dict) else dst
            tasks.append({"kind": "cross", "address": f"{src} → {dst}", "engine": eng,
                          "text": f"[A] {ta}\n[B] {tb}",
                          "reason": str(c.get("reason") or "跨条目路由")})
    return tasks


class OpenAICompatibleBackend:
    """最小 OpenAI 兼容 /chat/completions 客户端（仅标准库）。"""

    def __init__(self, base_url: Optional[str] = None, model: Optional[str] = None,
                 api_key: Optional[str] = None, timeout: float = 90.0):
        self.base_url = (base_url or os.environ.get("HIPPO_JOINT_BASE_URL") or "").strip()
        self.model = (model or os.environ.get("HIPPO_JOINT_MODEL") or "").strip()
        if api_key is None:
            api_key = os.environ.get("HIPPO_JOINT_API_KEY", "")
        self._api_key = api_key or ""
        self.timeout = float(timeout)

    def ready(self) -> bool:
        return bool(self.base_url and self.model)

    def describe(self) -> dict:
        return {"type": "openai-compatible", "base_url": self.base_url,
                "model": self.model, "api_key_present": bool(self._api_key)}

    def endpoint(self) -> str:
        base = self.base_url.rstrip("/")
        if base.endswith("/chat/completions"):
            return base
        return base + "/chat/completions"

    def complete(self, system: str, user: str, temperature: float = 0.2) -> str:
        if not self.ready():
            raise JointEngineError("未配置推理后端：需要 HIPPO_JOINT_BASE_URL 与 HIPPO_JOINT_MODEL")
        payload = {"model": self.model, "temperature": temperature,
                   "messages": [{"role": "system", "content": system},
                                {"role": "user", "content": user}]}
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self._api_key:
            headers["Authorization"] = "Bearer " + self._api_key
        req = urllib.request.Request(
            self.endpoint(), data=json.dumps(payload).encode("utf-8"),
            headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            detail = ""
            try:
                detail = exc.read().decode("utf-8", errors="replace")[:300]
            except Exception:
                pass
            raise JointEngineError(f"HTTP {exc.code} {exc.reason}: {detail}") from None
        except urllib.error.URLError as exc:
            raise JointEngineError(f"连接失败：{exc.reason}") from None
        except Exception as exc:  # 超时等
            raise JointEngineError(f"调用失败：{type(exc).__name__}: {exc}") from None
        try:
            data = json.loads(raw)
            content = data["choices"][0]["message"]["content"]
        except Exception:
            raise JointEngineError("后端响应不是可识别的 Chat Completions JSON") from None
        if isinstance(content, list):  # 某些兼容实现返回 content parts
            content = "".join(str(p.get("text", "")) for p in content
                              if isinstance(p, dict))
        text = str(content).strip()
        if not text:
            raise JointEngineError("后端返回空内容")
        return text


def build_messages(task: dict, max_chars: int = 4000) -> tuple:
    profile = ENGINE_PROFILES.get(task.get("engine", ""), _DEFAULT_PROFILE)
    limit = max(200, int(max_chars))
    body = str(task.get("text") or "")[:limit]
    user = (f"路由通道：{task.get('engine')}\n任务类型：{task.get('kind')}\n"
            f"地址/来源：{task.get('address')}\n路由理由：{task.get('reason')}\n"
            f"--- 条目原文（截断上限 {limit} 字）---\n{body}\n--- 结束 ---")
    return profile["system"], user, profile["label"]


def run_joint(store: dict, backend: OpenAICompatibleBackend,
              max_calls: int = 20, max_chars: int = 4000,
              include_cross: bool = True,
              only_engines: Optional[List[str]] = None) -> dict:
    """真正执行路由：每条任务调用一次后端，失败逐条留痕，不吞错。"""
    if not backend.ready():
        raise JointEngineError(
            "未配置推理后端。请设置 HIPPO_JOINT_BASE_URL、HIPPO_JOINT_MODEL"
            "（云端还需 HIPPO_JOINT_API_KEY），或先使用 --dry-run 只查看路由计划。")
    tasks = collect_tasks(store, include_cross=include_cross, only_engines=only_engines)
    limit = max(0, int(max_calls))
    selected = tasks[:limit] if limit else tasks
    results = []
    for task in selected:
        system, user, label = build_messages(task, max_chars=max_chars)
        t0 = time.time()
        rec = {"kind": task["kind"], "address": task["address"],
               "engine": task["engine"], "profile": label}
        try:
            content = backend.complete(system, user)
            rec.update({"status": "ok", "content": content})
        except Exception as exc:
            rec.update({"status": "error", "error": f"{type(exc).__name__}: {exc}"[:500]})
        rec["elapsed_s"] = round(time.time() - t0, 3)
        results.append(rec)
    ok = sum(1 for r in results if r["status"] == "ok")
    return {"schema": SCHEMA, "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "backend": backend.describe(), "routed_tasks": len(tasks),
            "selected": len(selected), "skipped_by_limit": max(0, len(tasks) - len(selected)),
            "summary": {"ok": ok, "error": len(results) - ok},
            "results": results}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m hippo1.joint_engine",
        description=("联合推理执行器：读取深度整理回写的 engine_route，把候选推理任务"
                     "逐条提交给 OpenAI 兼容后端。结果是候选，不是已证实事实。"))
    ap.add_argument("--store", required=True, help="indefinite_integral_structure.cjs 产出的 *_structured.json")
    ap.add_argument("--out", default=None, help="推理报告 JSON（默认 <store>_joint.json）")
    ap.add_argument("--dry-run", action="store_true", help="只列出路由计划，不调用后端")
    ap.add_argument("--base-url", default=None, help="覆盖 HIPPO_JOINT_BASE_URL（如 https://api.deepseek.com/v1）")
    ap.add_argument("--model", default=None, help="覆盖 HIPPO_JOINT_MODEL")
    ap.add_argument("--timeout", type=float, default=90.0)
    ap.add_argument("--max-calls", type=int, default=20, help="本次最多调用后端次数；0=不限（默认 20，控制耗时与费用）")
    ap.add_argument("--max-chars", type=int, default=4000, help="每个条目送入后端的最大字符数")
    ap.add_argument("--no-cross", action="store_true", help="不执行跨条目路由，只跑每个条目的路由")
    ap.add_argument("--engine", action="append", default=[], help="只运行指定通道（可多次）")
    args = ap.parse_args(argv)
    p = Path(args.store)
    if not p.is_file():
        print(f"[联合引擎] 找不到仓文件：{p}", file=sys.stderr)
        return 2
    try:
        store = json.loads(p.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"[联合引擎] 仓文件不是有效 JSON：{type(exc).__name__}", file=sys.stderr)
        return 2
    tasks = collect_tasks(store, include_cross=not args.no_cross,
                          only_engines=args.engine or None)
    if not tasks:
        print("[联合引擎] 仓内没有 engine_route。请先用 indefinite_integral_structure.cjs 处理标准仓。", file=sys.stderr)
        return 2
    if args.dry_run:
        print(f"[联合引擎] dry-run：共 {len(tasks)} 条路由任务（未调用任何后端）")
        for t in tasks[:args.max_calls or len(tasks)]:
            print(f"  [{t['kind']}] {t['engine']} ← {t['address'][:90]}")
        return 0
    backend = OpenAICompatibleBackend(base_url=args.base_url, model=args.model, timeout=args.timeout)
    try:
        report = run_joint(store, backend, max_calls=args.max_calls, max_chars=args.max_chars,
                           include_cross=not args.no_cross, only_engines=args.engine or None)
    except JointEngineError as exc:
        print(f"[联合引擎] {exc}", file=sys.stderr)
        return 2
    out = Path(args.out) if args.out else p.with_name(p.stem + "_joint.json")
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    s = report["summary"]
    print(f"[联合引擎] 任务 {report['routed_tasks']}｜本次 {report['selected']}｜"
          f"成功 {s['ok']}｜失败 {s['error']}｜未执行（超上限）{report['skipped_by_limit']}")
    print(f"[联合引擎] 报告：{out}（候选推论，需人工复核）")
    if s["error"] == 0:
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
