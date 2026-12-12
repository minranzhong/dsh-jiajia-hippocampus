r"""router_table.py —— 第二十层·路由表运行时解析器（唯一地址入口）

主人硬规矩的落地件：逻辑名→物理位置只许经过这里。
解析序：env_override → 候选根序回退 → abs_fallback（启用即 stderr
告警——兜底是失败态不是常态）→ 全败抛 PointerUnresolvable（显式，
禁静默吞）。路由表文件本身找不到时退回内置登记（BUILTIN，登记态
非硬编码债——它就是 pointers.json 的包内副本语义）。

用法（调用方只拿逻辑名）：
    from hippo1.router_table import resolve_path, resolve_endpoint
    url = resolve_endpoint("ollama端点")          # 127.0.0.1:11434
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

# 内置登记（pointers.json 不可达时的保底，逐条对应注册表条目）
BUILTIN_ENDPOINTS = {"ollama端点": ("127.0.0.1:11434", "OLLAMA_HOST"),
                     "dsh_web端点": ("127.0.0.1:3090", "DSH_WEB_PORT"),
                     "serve_bind": ("127.0.0.1:37717", "DSH_SERVE_BIND")}


class PointerUnresolvable(Exception):
    """路由表解析全败——显式失败，禁止静默降级。"""


def _table():
    """表源序（主人纠偏"跑出过头"的落点）：包内表优先（自足，随包分发、
    插件自己管自己），工作区表其次（跨插件全景），BUILTIN 最后保底。"""
    here = Path(__file__).resolve().parent
    cands = [here / "pointers.json"]

    def _ws_anchors():
        """工作区锚：DSH_WS 环境变量＋here 向上逐级找含工具脚本/
        pointers.json 的目录——不猜 parents 深度（包态/开发主仓态层级
        不同，硬索引必崩——千问 D1）。"""
        outs = []
        env = os.environ.get("DSH_WS", "")
        if env:
            outs.append(Path(env))
        a = here
        for _ in range(6):
            a = a.parent
            if (a / "工具脚本").is_dir() or (a / "pointers.json").is_file():
                outs.append(a)
        return outs

    for base in _ws_anchors():
        cands.append(base / "工具脚本" / "01_运行中" / "pointers.json")
    for p in cands:
        try:
            if p.is_file():
                return json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
    return None


def resolve_endpoint(name: str) -> str:
    """逻辑名→host:port。env 覆盖优先（运行态意图大于登记态）。"""
    tab = _table()
    env = None
    ep = None
    if tab:
        for e in tab:
            if e.get("name") == name and e.get("type") == "端点":
                ep = e.get("endpoint")
                env = e.get("env_override")
                break
    if env:
        v = os.environ.get(env, "")
        if v:
            return v
    if ep:
        return ep
    if name in BUILTIN_ENDPOINTS:
        ep, env = BUILTIN_ENDPOINTS[name]
        if env and os.environ.get(env):
            return os.environ[env]
        return ep
    raise PointerUnresolvable(f"端点未登记: {name}")


def _pkg_root():
    """自足包布局探测：hippo1 同级有 registry/ 而无 06_通用尺 → 包根即
    self/ws（分发包拷到任何机器任何目录都成立，不依赖工作区深度）。"""
    here = Path(__file__).resolve().parent
    return here.parent if (here.parent / "registry").is_dir() else None


def _root_of(anchor: str) -> Path:
    """锚语义（与 check_pointers 同口径）。here=hippo1 包目录，沿路径：
    parents[0]=02_内核 [1]=海马体V1件根 [2]=evolution [3]=知识与文档
    [4]=DSHDownload(工作区) [5]=deepseekharness(宿主)。
    自足包布局（10_聚合发布形态/外人机器）：一切锚收到包根。"""
    here = Path(__file__).resolve().parent
    user = Path(os.environ.get("USERPROFILE", str(Path.home())))
    pkg = _pkg_root()
    if pkg is not None:
        return {"pkg": here, "self": pkg, "ws": pkg, "host": pkg,
                "user": user}.get(anchor, Path(os.environ.get(
                    "DSH_WS", str(pkg))))
    ws = here.parents[4]                           # DSHDownload/
    return {"pkg": here, "self": here.parents[1], "ws": ws, "host":
            here.parents[5], "user": user}.get(
        anchor, Path(os.environ.get("DSH_WS", str(ws))))


def resolve_path(name: str):
    """逻辑名→Path（目录/文件型）。候选根回退→锚根→abs_fallback（告警）。"""
    tab = _table()
    # 注意：__file__ 是文件不是目录——parents[0]=hippo1 [2]=件根 [5]=工作区
    # 自足包布局收根，防外人机器 IndexError
    pkg = _pkg_root()
    ws = Path(os.environ.get("DSH_WS")
              or (str(pkg) if pkg else Path(__file__).resolve().parents[5]))
    if tab:
        for e in tab:
            if e.get("name") != name or e.get("type") == "端点":
                continue
            roots = [Path(r) if Path(r).is_absolute() else ws / r
                     for r in e.get("root_anchor_candidates", [])]
            if e.get("anchor") in ("pkg", "self", "ws", "user", "host"):
                roots.append(_root_of(e["anchor"]) / e.get("subpath", ""))
            for base in roots:
                p = (base / e["subpath"]
                     if not e.get("anchor") or e["anchor"]
                     not in ("pkg", "self", "ws", "user", "host")
                     else base)
                try:
                    if p.exists():
                        return p
                except OSError:
                    continue
            fb = e.get("abs_fallback")
            if fb:
                p = Path(fb) / e.get("subpath", "")
                if p.exists():
                    print(f"[router_table] ⚠ abs_fallback 启用：{name}"
                          f"（候选根全败，兜底是失败态）", file=sys.stderr)
                    return p
            if e.get("expect_dead"):
                raise PointerUnresolvable(f"化石区（预期已死）: {name}")
            raise PointerUnresolvable(f"路由全败: {name}")
    raise PointerUnresolvable(f"路由表不可达，逻辑名未内置: {name}")
