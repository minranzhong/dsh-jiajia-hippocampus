r"""serve.py —— 前端基础接口：给开发者的手动输入界面（HTTP JSON-RPC）

设计方 2026-12-08："写一个当前能直接手动输入的、给人用的界面，提供前端基础接口。
  我这里就不用了，这活给其他想要玩出更多花样的开发者用。"

所以：**只给接口，不做 UI**——任何网页/桌面/脚本界面都通过这一个入口调全部功能：

    POST http://127.0.0.1:37717/api
    {"cmd": "ask", "args": {"text": "你的主张"}}
    → {"ok": true, "result": {...}, "writable": false}

    GET  http://127.0.0.1:37717/api/help     # 全部命令与参数自述（开发者可自探）

约定：零第三方依赖（纯标准库）；单实例；一切结果都是候选（writable=False 贯穿）；
layers 开关在 hippo.config.json 里，关掉的层接口直接拒绝——配置界面＝这个文件。

启动：python hippo.py serve        （聚合包根目录）
"""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict

from .config import Config

def _find_root() -> Path:
    """包根向上定位：真源布局（06_通用尺）与聚合包布局（registry/models）
    都能对——实证发现：写死 parents[2] 在聚合包里错一层，
    Registry 对不存在路径返回空表不报错，错误一路伪装成"没有锚"。"""
    for p in Path(__file__).resolve().parents:
        if any((p / d).is_dir() for d in ("registry", "06_通用尺", "models")):
            return p
    return Path(__file__).resolve().parents[1]


PKG_ROOT = _find_root()


def _reg_file(cfg: Config) -> Path:
    """定稿表定位：聚合包布局 registry/ 优先，真源布局 06_通用尺/ 兜底；
    两处都没有就当场 FileNotFoundError——
    让空注册表伪装成"没有锚"再往下漏，是这次 sleep 事故的根因，堵死。"""
    cand = PKG_ROOT / cfg.get("registry_path")
    if cand.is_file():
        return cand
    alt = PKG_ROOT / "06_通用尺" / "注册表_定稿.json"
    if alt.is_file():
        return alt
    raise FileNotFoundError(f"定稿表不存在（试过 {cand} 与 {alt}）")


def dispatch(cmd: str, args: Dict[str, Any], cfg: Config) -> dict:
    """纯函数分发：不启动 HTTP 也能单测——界面层与逻辑层正交。"""
    if cmd == "help":
        return {"ok": True, "commands": COMMANDS}
    if cmd == "config.get":
        return {"ok": True, "result": cfg.data}
    if cmd == "config.set":
        return {"ok": True, "result": cfg.set(args["key"], args["value"])}

    need = {"ask": "registry", "read": "read", "route": "registry",
            "accept": "gate", "cascade": "cascade", "sleep": "replay",
            "highdim": "highdim", "micro": "micro", "gate_status": "gating",
            # G 补装：config 层开关与 serve 映射接上（此前开关形同虚设）
            "sentinel": "sentinel", "suspects": "organize",
            "merge": "organize", "concepts": "concepts",
            "changelog": "changelog"}
    layer = need.get(cmd)
    if layer and not cfg.enabled(layer):
        return {"ok": False, "error": f"层 {layer} 已在 hippo.config.json 关闭"}

    if cmd in ("ask", "read", "route"):
        from .encoder import NGramEncoder
        from .read import read
        from .registry import Registry
        rf = _reg_file(cfg)
        if not rf.is_file():
            return {"ok": False,
                    "error": f"定稿表不存在：{rf}——空注册表会伪装成'没有锚'，先拦"}
        enc = NGramEncoder()
        reg = Registry.load(rf, enc=enc)
        specs = [e.to_spec() for e in reg.entries.values()]
        text = args.get("text", "")
        if cmd == "route":
            return {"ok": True, "result": reg.route(text)}
        landed = []
        for sp in specs:
            r = read(text, sp, enc)
            if r["level"] is not None:
                landed.append({"ruler": sp.name, "id": sp.id,
                               "level": r["level"]})
        if cmd == "read":
            return {"ok": True, "result": {"text": text, "landed": landed}}
        from .cascade import cascade as _casc
        from .highdim import candidates as _hd
        c = _casc(text, specs, enc=enc)
        return {"ok": True, "result": {
            "text": text, "landed": landed,
            "cascade_code": c["final_code"], "org_level": c["org_level"],
            "verdict": c["verdict"],
            "highdim_candidates": [x["name"] for x in
                                   _hd(c["final_code"],
                                       methods_dir=PKG_ROOT /
                                       cfg.get("highdim.methods_dir"))]}}

    if cmd == "accept":
        from .encoder import NGramEncoder
        from .gate import accept
        from .spec import RulerSpec
        spec = RulerSpec.from_json(args["spec"])
        res = accept(spec, NGramEncoder())
        return {"ok": True, "result": {
            "usable": res["usable"],
            "checks": {k: v["pass"] for k, v in res["checks"].items()}}}

    if cmd == "cascade":
        from .cascade import cascade as _casc
        from .encoder import NGramEncoder
        from .registry import Registry
        enc = NGramEncoder()
        reg = Registry.load(_reg_file(cfg), enc=enc)
        r = _casc(args.get("text", ""),
                  [e.to_spec() for e in reg.entries.values()], enc=enc)
        return {"ok": True, "result": r}

    if cmd == "sleep":
        from .encoder import NGramEncoder
        from .registry import Registry
        from .replay import HippoIndex, LinkStore
        enc = NGramEncoder()
        reg = Registry.load(_reg_file(cfg), enc=enc)
        d = PKG_ROOT / "_serve_state"
        d.mkdir(exist_ok=True)
        idx = HippoIndex([e.to_spec() for e in reg.entries.values()], enc)
        lk = LinkStore(d / "serve_links.json")
        r = idx.sleep(args.get("texts", []), lk,
                      rounds=args.get("rounds", cfg.get("replay.sleep_rounds")))
        lk.save()
        return {"ok": True, "result": r}

    if cmd == "highdim":
        from .highdim import candidates
        from .cascade import cascade as _casc
        from .encoder import NGramEncoder
        from .registry import Registry
        enc = NGramEncoder()
        reg = Registry.load(_reg_file(cfg), enc=enc)
        c = _casc(args.get("text", ""),
                  [e.to_spec() for e in reg.entries.values()], enc=enc)
        cands = candidates(c["final_code"],
                           methods_dir=PKG_ROOT / cfg.get("highdim.methods_dir"))
        return {"ok": True, "result": {"code": c["final_code"],
                                       "candidates": cands}}

    if cmd == "micro":
        from .micro import micro_organize
        from .modelrouter import ModelRouter
        from .modelrouter import load_model_sources
        r = micro_organize(args.get("text", ""), args.get("code", ""),
                           methods=args.get("methods"),
                           router=ModelRouter(load_model_sources(
                               PKG_ROOT / cfg.get("micro.models_dir"))))
        return {"ok": True, "result": r}

    if cmd == "gate_status":
        from .gating import Gate
        g = Gate(PKG_ROOT / "_serve_state" / "gate.json")
        return {"ok": True, "result": {"mode": g.mode,
                                       "queued": len(g.queue)}}

    # ── 仓口四件（v1.22 管线巡检补接：audit/view/store_sleep/consult，
    #    全部吃仓文件路径，与 CLI 22 命令同源同实现）──
    if cmd in ("audit", "view", "store_sleep", "consult"):
        from .consult import consult as _cc
        from .encoder import NGramEncoder
        from .registry import Registry
        from .semtable import BuiltinSemEncoder
        from .vector_store import VectorStore, audit_items
        from .view import store_html
        from dataclasses import replace as _rep
        sp = args.get("store", "")
        p = Path(sp) if sp else None
        if not p or not p.is_file():
            return {"ok": False, "error": f"仓文件不存在：{sp}"}
        enc2 = NGramEncoder()
        sem2 = BuiltinSemEncoder()
        reg = Registry.load(_reg_file(cfg), enc=enc2)
        specs = [_rep(e.to_spec(), origin=None, anchor_fp=None,
                      encoder_fp=None, radius=0.722)
                 for e in reg.entries.values()]
        ax = {s.id for s in specs if s.role == "axis"}
        if cmd == "audit":
            d = json.loads(p.read_text(encoding="utf-8"))
            items = d["items"] if isinstance(d, dict) else d
            return {"ok": True, "result": audit_items(items, ax)}
        if cmd == "view":
            return {"ok": True, "result": store_html(
                p, out_path=args.get("out"), axis_ids=ax)}
        mate = p.with_name(p.name.replace("_整", "_生"))
        vs = VectorStore(mate if mate.is_file() else p, p, enc2, sem2,
                         specs=specs)
        if cmd == "store_sleep":
            r = vs.sleep(args.get("rounds", 10))
            vs.save()
            return {"ok": True, "result": r}
        return {"ok": True, "result": _cc(args.get("query", ""), vs)}

    # ── 整理层七口（v1.22 管线修正：serve 与 CLI 同源全口，门不再挂旧房）──
    if cmd == "organize":
        from .organize import organize as _org
        from .encoder import NGramEncoder
        from .read import read as _rd
        from .registry import Registry
        from .semtable import BuiltinSemEncoder
        from dataclasses import replace as _rep
        p = Path(str(args.get("file", "")))
        if not p.is_file():
            return {"ok": False, "error": f"档案不存在：{p}"}
        raw = p.read_bytes()
        if p.suffix == ".zstd":
            try:
                import zstandard
            except ImportError:
                return {"ok": False, "error": "zstd 需可选依赖 zstandard"}
            raw = zstandard.ZstdDecompressor().stream_reader(
                open(p, "rb")).read()
        enc2 = NGramEncoder()
        reg = Registry.load(_reg_file(cfg), enc=enc2)
        specs = [_rep(e.to_spec(), origin=None, anchor_fp=None,
                      encoder_fp=None) for e in reg.entries.values()]
        res = _org(raw, BuiltinSemEncoder(), specs, _rd, {})
        land = sum(1 for c in res["cores"] if c["land"])
        if args.get("out"):
            Path(args["out"]).write_text(
                json.dumps({"rows": res["rows"], "cores": res["cores"]},
                           ensure_ascii=False), encoding="utf-8")
        return {"ok": True, "result": {
            "cores": len(res["cores"]), "landed": land,
            "fiction_mode": res["fiction_mode"],
            "rows": len(res["rows"])}}

    if cmd == "sentinel":
        from .sentinel import check as _chk, verdict as _vd
        from .semtable import BuiltinSemEncoder
        p = Path(str(args.get("lib", "")))
        if not p.is_file():
            return {"ok": False, "error": f"库文件不存在：{p}"}
        data = json.loads(p.read_text(encoding="utf-8"))
        rep = _chk(data["rows"], data["cores"], BuiltinSemEncoder())
        return {"ok": True, "result": {"report": rep, "verdict": _vd(rep)}}

    if cmd == "concepts":
        from .concepts import ConceptRegistry
        cr = ConceptRegistry()
        if args.get("resolve"):
            return {"ok": True, "result": cr.resolve(args["resolve"])}
        if args.get("expand"):
            con = cr.expand(args["expand"])
            return {"ok": bool(con), "result": con}
        return {"ok": True, "result": {"count": len(cr.concepts),
                                       "concepts": [c["concept"] for c in
                                                    cr.concepts]}}

    if cmd == "changelog":
        from .changelog import history
        hst = history(file=args["file"]) if args.get("file") else history()
        return {"ok": True, "result": {"total": len(hst),
                                       "recent": hst[-10:]}}

    if cmd == "merge":
        from .crossmerge import merge as _m
        libs = {}
        for lp in args.get("libs", []):
            q = Path(lp)
            if q.is_file():
                data = json.loads(q.read_text(encoding="utf-8"))
                libs[q.stem] = data.get("cores", data)
        if len(libs) < 2:
            return {"ok": False, "error": "merge 需要 ≥2 个存在的库文件"}
        led = _m(libs)
        if args.get("out"):
            Path(args["out"]).write_text(
                json.dumps(led, ensure_ascii=False, indent=1),
                encoding="utf-8")
        return {"ok": True, "result": led["stats"]}

    if cmd == "suspects":
        from . import suspects as SUS
        lib = SUS.DEFAULT_LIB
        if not lib.is_file():
            return {"ok": True, "result": {"suspects": [], "decided": []}}
        data = json.loads(lib.read_text(encoding="utf-8"))
        return {"ok": True, "result": {
            "pending": len(data.get("suspects", [])),
            "decided": len(data.get("decided", [])),
            "top": data.get("suspects", [])[:10]}}

    if cmd == "sweep":
        from .sweep import patrol, verdict as _svd
        rep = patrol(args.get("registry") or str(_reg_file(cfg)))
        return {"ok": all(r.get("ok") for r in rep),
                "result": {"verdict": _svd(rep), "layers": rep}}

    return {"ok": False, "error": f"未知命令 {cmd}，先调 help"}


COMMANDS = {
    "help":      "返回本表",
    "ask":       "{text} —— 一句话全旅程：18 轴落位＋触发环码＋高维候选法",
    "read":      "{text} —— 仅 18 轴落位清单",
    "route":     "{text} —— 注册表名字路由",
    "accept":    "{spec: RulerSpec json} —— 七问验收",
    "cascade":   "{text} —— 五步环（整理识别压缩推理再循环）",
    "sleep":     "{texts: [...], rounds?} —— 高频遍历睡眠（引擎计时）",
    "highdim":   "{text} —— 按码路由高维方法候选列表",
    "micro":     "{text, code, methods?} —— 深度整理模型路由（节能门内置）",
    "gate_status": "两态门控现状",
    "audit":     "{store} —— 仓宪法体检 C1-C4（违宪点名）",
    "view":      "{store, out?} —— 活仓页面组生成",
    "store_sleep": "{store, rounds?} —— 仓睡眠重放（区别于 replay 的 sleep）",
    "consult":   "{store, query} —— 三引擎五档路由（何时召海马体）",
    "organize":  "{file, out?} —— 整理会话档案（v1/v4/zstd 自动探测）",
    "sentinel":  "{lib} —— 七断言体检报而不裁",
    "concepts":  "{resolve?|expand?} —— 概念注册表查询",
    "changelog": "{file?} —— 变更台账（缺省全量近 10 条）",
    "merge":     "{libs:[...], out?} —— 跨会话提炼",
    "suspects":  "{} —— 隔离区现状（在案/已判/top10）",
    "sweep":     "{} —— 全山巡检五层",
    "config.get": "读 hippo.config.json 全量",
    "config.set": "{key: 'replay.margin', value: 0.05} —— 写一个键",
}


class _Handler(BaseHTTPRequestHandler):
    cfg: Config = None      # 类注入

    def _send(self, code: int, obj: dict) -> None:
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")   # 给前端开发者
        self.end_headers()
        self.wfile.write(raw)

    def do_OPTIONS(self):
        self._send(200, {"ok": True})

    def do_GET(self):
        if self.path.startswith("/api/help"):
            self._send(200, {"ok": True, "commands": COMMANDS})
        else:
            self._send(404, {"ok": False, "error": "用 POST /api 或 GET /api/help"})

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(n).decode("utf-8"))
            res = dispatch(body.get("cmd", ""), body.get("args") or {}, self.cfg)
            res.setdefault("writable", False)
            self._send(200, res)
        except Exception as e:
            self._send(400, {"ok": False, "error": f"{type(e).__name__}: {e}"})

    def log_message(self, *a):
        pass                # 安静服务，不刷屏


def serve(cfg: Config) -> None:
    _Handler.cfg = cfg
    from .router_table import resolve_endpoint
    _sb = cfg.get("serve.host", ""), cfg.get("serve.port", 0)
    if not (_sb[0] and _sb[1]):
        _ep = resolve_endpoint("serve_bind")
        _host, _, _port = _ep.partition(":")
        _sb = (_sb[0] or _host, _sb[1] or int(_port))
    addr = _sb
    httpd = ThreadingHTTPServer(addr, _Handler)
    print(f"前端基础接口已启动：POST http://{addr[0]}:{addr[1]}/api "
          f"｜ GET /api/help ｜ 配置＝hippo.config.json")
    httpd.serve_forever()
