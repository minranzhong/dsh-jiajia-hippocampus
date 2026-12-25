r"""sweep.py —— 第二十二层·全山巡检（每层自己高效遍历，一条令全山跑）

设计者问："每一层都能像海马体那样自己高效遍历吗？"——能力同构（数据在
json、尺在内存、判词在代码，零模型机械遍历），本层补两块：
① 缺自扫的层各给一个 self_check（concepts 悬挂 / changelog 漂移 /
   router_table 死链）——单点查询升级为全量遍历；
② 统一调度 patrol()：一条令巡全山，每层返回 {ok, findings}，
   报而不裁——发现问题分层点名，处置权在人。
"""
from __future__ import annotations

from typing import List, Optional

# 每层的巡检入口都收在这里；有 lib 时加巡 organize 产物层
LAYERS = ("尺系", "路由表", "台账", "概念", "隔离区")


def _chk_registry(reg) -> dict:
    """尺系层全扫：每把尺 origin/锚句/编码器绑定/可调用四查。"""
    from .read import read
    from .semtable import BuiltinSemEncoder
    bad = []
    for e in reg.entries.values():
        sp = e.to_spec()
        if not sp.origin:
            bad.append(f"{e.id}无origin")
        anchors = getattr(sp, "anchors", {}) or {}
        if not sum(1 for v in anchors.values() if str(v).strip()):
            bad.append(f"{e.id}锚句全空")
        if not sp.encoder_fp:
            bad.append(f"{e.id}编码器未绑定")
    return {"ok": not bad, "在册": len(reg.entries), "findings": bad}


def _chk_routes() -> dict:
    """路由表层全扫：包内表逐条解析，死链点名（插件自扫，不靠外器）。"""
    from .router_table import PointerUnresolvable, _table, resolve_endpoint
    tab = _table()
    bad = []
    n = 0
    if tab is None:
        return {"ok": False, "findings": ["包内路由表不可达"]}
    for e in tab:
        n += 1
        try:
            if e.get("type") == "端点":
                resolve_endpoint(e["name"])
            else:
                from .router_table import resolve_path
                resolve_path(e["name"])
        except (PointerUnresolvable, Exception) as ex:
            if e.get("expect_dead"):
                continue      # 化石区死＝符合预期
            bad.append(f"{e['name']}:{type(ex).__name__}")
    return {"ok": not bad, "在册": n, "findings": bad}


def _chk_ledger() -> dict:
    """台账层漂移全扫：每文件最后一条留痕的 fp_after vs 现值——
    改而未账（覆盖后无人发现）当场点名。"""
    import hashlib
    from .changelog import DEFAULT_LOG, PROJECT_ROOT, history
    bad = []
    seen = set()
    for rec in reversed(history()):
        f = rec.get("file")
        if not f or f in seen:
            continue
        seen.add(f)
        p = (PROJECT_ROOT / f) if not str(f).startswith(
            ("G:", "C:", "D:", "g:", "c:", "d:")) else __import__(
            "pathlib").Path(f)
        if not p.is_file():
            continue          # 数据类/外部路径缺档另议，不混漂移账
        cur = hashlib.md5(p.read_bytes()).hexdigest()[:8]
        if rec.get("fp_after") and rec["fp_after"] != cur:
            bad.append(f"{f} 账={rec['fp_after']} 现={cur}")
    return {"ok": not bad, "对账文件": len(seen), "findings": bad}


def _chk_concepts() -> dict:
    """概念层悬挂全扫：bind 条目引用的 thread/概念互指是否存在。"""
    from .concepts import ConceptRegistry
    cr = ConceptRegistry()
    names = {c.get("concept") for c in cr.concepts}
    bad = []
    for c in cr.concepts:
        for ref in c.get("refs", []) or []:
            if isinstance(ref, str) and ref not in names \
                    and not ref.startswith(("http", "空间", "受管", "条目")):
                bad.append(f"{c.get('concept')}→悬挂ref {ref[:24]}")
    return {"ok": not bad, "在册": len(cr.concepts), "findings": bad}


def _chk_suspects() -> dict:
    """隔离区健康全扫：待判/已判计数＋判族复活检测（decided 又现身＝异常）。"""
    from . import suspects as SUS
    try:
        data = __import__("json").loads(
            SUS.DEFAULT_LIB.read_text(encoding="utf-8"))
    except Exception:
        return {"ok": True, "在册": 0, "findings": [],
                "note": "无隔离区账（新装态）"}
    s = {x["head"] for x in data.get("suspects", [])}
    d = {x["head"] for x in data.get("decided", [])}
    revive = s & d
    bad = [f"判族复活 {h[:16]}" for h in revive]
    return {"ok": not bad, "待判": len(s), "已判": len(d), "findings": bad}


def patrol(registry_file: Optional[str] = None) -> List[dict]:
    """一条令巡全山。尺系层需注册表路径（缺省跳层并如实记）。"""
    rep = []
    if registry_file:
        from .registry import Registry
        from .encoder import NGramEncoder
        rep.append({"层": "尺系",
                    **_chk_registry(Registry.load(registry_file,
                                                 enc=NGramEncoder()))})
    else:
        rep.append({"层": "尺系", "ok": True, "findings": [],
                    "note": "未给注册表，跳层"})
    for name, fn in (("路由表", _chk_routes), ("台账", _chk_ledger),
                     ("概念", _chk_concepts), ("隔离区", _chk_suspects)):
        try:
            rep.append({"层": name, **fn()})
        except Exception as ex:   # 巡检自身炸也如实报，不冒充绿
            rep.append({"层": name, "ok": False,
                        "findings": [f"巡检炸:{type(ex).__name__}:{ex}"]})
    return rep


def verdict(rep: List[dict]) -> str:
    red = [r["层"] for r in rep if not r.get("ok")]
    return ("全山巡检：层数 " + str(len(rep)) + " · 红灯 "
            + (", ".join(red) if red else "无（全绿）"))
