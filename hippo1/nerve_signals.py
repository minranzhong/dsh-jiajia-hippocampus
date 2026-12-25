r"""nerve_signals.py —— 第二十七层：神经信号脚本层（项目约定（12-12）案）

原理（海马体功能推演）：高频遍历的前提是"一个方向整理完了"——
整理完 ≠ 结束，而是**发信号**：信号沿神经节点链路传导
（抽查该轮整理→发现问题→修建/挂账→换下一方向），每条链路
对应一个方向/事件。海马体由此获得"自己调用整理脚本"的能力：
不是定时器轮询，是事件驱动的神经冲动。

设计：
  SIGNALS ＝ 信号登记表（名→链路步骤，每步＝说明＋可调用）
  fire(信号, ctx) ＝ 传导：逐步执行，留痕台账，单步失败断链
                     上报（不硬续——神经断了要能看出来）
  台账 ＝ 判据/神经信号台账.json（时间/信号/各步结果）
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path


def _ledger_path() -> Path:
    """台账地址三级策略（12-12 云审计 T5 修：分发环境无 12_整理实测
    目录，旧硬编码路径 fire 不崩但台账**静默丢失**——神经活动必须
    可审计，地址解析不了就退到包工作区，绝不静默丢账）：
    ① HIPPO_HOME 环境变量显式指定；② 母体件树路径存在照旧；
    ③ 分发环境落包根 .hippo_work/。"""
    env = os.environ.get("HIPPO_HOME")
    if env:
        return Path(env) / "神经信号台账.json"
    p = Path(__file__).resolve().parent.parent.parent \
        / "12_整理实测" / "判据" / "神经信号台账.json"
    if p.parent.is_dir():
        return p
    return Path(__file__).resolve().parent.parent / ".hippo_work" \
        / "神经信号台账.json"


LEDGER = _ledger_path()

# 链路步骤＝(步骤名, 可调用 fn(ctx)->dict)；可调用由注册方注入
# （内核不 import 整理脚本——方向解耦，脚本层自挂神经）
SIGNALS: dict[str, list[tuple[str, object]]] = {}


def register(signal: str, steps: list[tuple[str, object]]) -> None:
    """挂一条神经链路（幂等：同名覆盖＝重接神经）。"""
    SIGNALS[signal] = list(steps)


def fire(signal: str, ctx: dict | None = None) -> dict:
    """传导一次神经冲动：逐步执行，留痕，断链如实报。"""
    # 12-12 云审计实锤：`ctx or {}` 会把调用方传入的**空 dict**换成
    # 新对象（空 dict 是 falsy）——中继语义被 falsy 陷阱偷换。显式判 None。
    ctx = {} if ctx is None else ctx
    steps = SIGNALS.get(signal)
    if not steps:
        return {"signal": signal, "ok": False, "reason": "无此神经通路",
                "steps": []}
    trace, ok = [], True
    for name, fn in steps:
        try:
            # 共享 ctx：反射弧各步续传同一上下文（12-12 修：传副本
            # 断中继——前步产出的 orphans/clusters 后步收不到）
            r = fn(ctx)
            trace.append({"step": name, "result": r if isinstance(r, dict)
                          else {"v": str(r)[:120]}})
            if isinstance(r, dict) and r.get("halt"):
                ok = False
                break                      # 主动断链（如抽查判红）
        except Exception as e:              # noqa: BLE001
            trace.append({"step": name, "error": f"{type(e).__name__}: {e}"})
            ok = False
            break                          # 断链上报，不硬续
    # ctx 摘要入台账（12-14 补欠账：不留 ctx 则"哪个方向完成"不可溯；
    # 截 200 字防膨胀，键值原样存）
    try:
        ctx_s = json.dumps(ctx, ensure_ascii=False)[:200]
    except (TypeError, ValueError):
        ctx_s = str(ctx)[:200]
    rec = {"at": time.strftime("%F %T"), "signal": signal, "ok": ok,
           "ctx": ctx_s, "steps": trace}
    try:
        # 12-12 云沙箱实锤修复：坏台账抛 JSONDecodeError（ValueError
        # 分支），except OSError 接不住→fire 全崩——台账一次损坏
        # 毒死整条神经。读失败按空账续（写侧自愈覆盖）
        led = json.loads(LEDGER.read_text("utf-8")) if LEDGER.is_file() else []
    except (OSError, ValueError):
        led = []
    try:
        led.append(rec)
        LEDGER.parent.mkdir(parents=True, exist_ok=True)   # 回退路径首写
        LEDGER.write_text(json.dumps(led[-500:], ensure_ascii=False,
                                     indent=1), "utf-8")
    except OSError:
        pass
    return rec


def history(signal: str = "", n: int = 10) -> list:
    """查看最近神经活动（传导记录＝可审计的反射弧）。"""
    if not LEDGER.is_file():
        return []
    try:
        led = json.loads(LEDGER.read_text("utf-8"))
    except (OSError, ValueError):
        return []                       # 坏账不炸查询（同上修）
    if signal:
        led = [x for x in led if x.get("signal") == signal]
    return led[-n:]
