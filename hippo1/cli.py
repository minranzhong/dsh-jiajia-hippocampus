# -*- coding: utf-8 -*-
"""cli.py —— 命令行入口：accept / read / rooms / lookup / house / register / registry / route / freeze / langcheck

用词跟房子一致：rooms＝报房间号（上架），lookup＝按房间号查人，
house＝给没地方住的向量造房子，register＝把尺子的名字登记进通用房子，
route＝一条向量该参考哪些已登记的尺（整理／推理／熔炼的调用口）。
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from . import report
from .semtable import BuiltinSemEncoder as _MAIN_ENC
from .activity import infer, relate, smelt
from .encoder import NGramEncoder
from .encoder_router import EncoderRouteError, EncoderRouter
from .gate import accept as gate_accept
from .house import MAX_DEPTH, build_houses
from .read import invariant_report, read
from .registry import SCHEMA, Registry
from .spec import RulerSpec
from .store import ROOT_FRAME, address, lookup


def _load(path: str) -> RulerSpec:
    return RulerSpec.from_json(json.loads(Path(path).read_text(encoding="utf-8")))


def _label(spec: RulerSpec) -> str:
    """呈现层用的短名：去掉 spec.name 里"（…）"的说明尾巴。"""
    return spec.name.split("（")[0].strip() or spec.id


def _dump(obj) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2))


GROUP_INDEX = """
命令组索引（27 命令按场景七组；外部经验同构：工具多则选错→按场景拆）：
  坐标读数   read rooms lookup route registry freeze langcheck
  仓与治理   accept register regrade audit sweep merge changelog
  整理管线   organize sentinel suspects
  检索路由   consult export view activity
  神经代谢   nerve sleep cards
  场景造尺   house concepts litwords
  工程交付   （setup.py 一键自检 · 样本/ 模板与机检器）
"""


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="hippo1", description="海马体 V1 · 坐标系统（大房子）",
        epilog=GROUP_INDEX,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    q = sub.add_parser("accept", help="验收：六问算法闸（这把尺能不能当走廊）")
    q.add_argument("--spec", required=True)
    q.add_argument("--others", action="append", default=[],
                   help="同房子的其他尺 spec（用于 A6 正交检验）")

    q = sub.add_parser("read", help="读一条记忆：房间号 + 在不在的证据")
    q.add_argument("--spec", required=True)
    q.add_argument("--text", action="append", required=True)
    q.add_argument("--encoder", default="auto",
                   help="读数磁头：auto（默认，跟随尺声明的坐标系）｜ngram｜semtable｜corpsem:<词表.json>")

    q = sub.add_parser("rooms", help="上架一批记忆：每把尺各报各的房间号（不竞选）")
    q.add_argument("--spec", action="append", required=True)
    q.add_argument("--file", required=True, help="每行一条；自动写 绝对路径:行号")
    q.add_argument("--encoder", default="auto",
                   help="读数磁头：auto（默认，逐尺跟随声明的坐标系）｜ngram｜semtable｜corpsem:<词表.json>")

    q = sub.add_parser("lookup", help="按房间号查人：先报房间号，再看谁在里面")
    q.add_argument("--spec", required=True)
    q.add_argument("--level", type=int, required=True)
    q.add_argument("--corpus", required=True, help="已上架的语料文件（每行一条）")
    q.add_argument("--encoder", default="auto",
                   help="读数磁头：auto（默认，跟随尺声明的坐标系）｜ngram｜semtable｜corpsem:<词表.json>")

    q = sub.add_parser("house", help="递归造房子：读不出的不硬塞，够格的另立新尺接住")
    q.add_argument("--spec", action="append", required=True)
    q.add_argument("--file", required=True, help="每行一条；自动写 绝对路径:行号")
    q.add_argument("--max-depth", type=int, default=None, help="递归深度上限（默认 3）")

    q = sub.add_parser("register",
                       help="把尺子的名字/概念登记进通用房子（注册表五问 R1~R5）")
    q.add_argument("--spec", required=True)
    q.add_argument("--name", default=None, help="登记名（缺省用 spec.name）")
    q.add_argument("--concept", default="", help="这把尺量的概念，如『火车的型号』")
    q.add_argument("--owner", choices=["common", "personal"], default="common",
                   help="common＝登记进通用房子可被调用；personal＝自己玩自己的")
    q.add_argument("--frame", default=None,
                   help="personal 尺的独立 frame（缺省 personal:<spec.id>）")
    q.add_argument("--axes", action="append", default=[],
                   help="通用轴 spec（第三方参照，用于 R4 可区分性判定）")
    q.add_argument("--registry", required=True, help="注册表 json 路径（不存在则新建）")

    q = sub.add_parser("registry", help="看注册表：登记了哪些尺（--call 按名字/概念取尺）")
    q.add_argument("--registry", required=True)
    q.add_argument("--call", default=None)

    q = sub.add_parser("route",
                       help="一条向量该参考哪些已登记的尺（整理/推理/熔炼的调用口）")
    q.add_argument("--registry", required=True)
    q.add_argument("--text", action="append", required=True)
    q.add_argument("--encoder", default="auto",
                   help="读数磁头：auto（默认，逐尺跟随注册表声明的坐标系）｜ngram｜semtable｜corpsem:<词表.json>")

    q = sub.add_parser("activity",
                       help="活动层：尺间组织 + 推理 + 熔炼（产物不写回坐标层）")
    q.add_argument("--spec", action="append", required=True)
    q.add_argument("--file", required=True, help="每行一条语料")
    q.add_argument("--min-support", type=int, default=2,
                   help="熔炼门槛：同一房间至少几条才产候选（默认 2）")

    q = sub.add_parser("freeze", help="冻结坐标系：写回 origin / anchor_fp")
    q.add_argument("--spec", required=True)
    q.add_argument("--origin", action="store_true")
    q.add_argument("--fingerprint", action="store_true")

    q = sub.add_parser("langcheck", help="语言层不变式自检")
    q.add_argument("--spec")
    q.add_argument("--text", action="append")

    # ── 整理层五命令（v1.21 新增：档案→记忆的全管线）──
    q = sub.add_parser("organize",
                       help="整理会话档案：六段管线出记忆库（含现实层/虚构态）")
    q.add_argument("--file", required=True,
                   help="session.jsonl 或 .jsonl.zstd（zstd 需可选依赖 zstandard）")
    q.add_argument("--registry", required=True, help="尺注册表 json")
    q.add_argument("--out", default=None, help="落盘 json（rows+cores 全量）")
    q.add_argument("--status", default=None,
                   help="旧库 json——审过的 status 随文本带走（人审闭环入口）")

    q = sub.add_parser("sentinel",
                       help="哨兵体检：对 organize 产物跑七断言（报而不裁）")
    q.add_argument("--lib", required=True, help="organize --out 产物")
    q.add_argument("--apply", default=None,
                   help="审查回写 [{rid,status,note}]（make_view 导出格式）")

    q = sub.add_parser("concepts",
                       help="概念注册表：--list 全量 / --expand 一名 / --resolve 文本命中")
    q.add_argument("--list", action="store_true")
    q.add_argument("--expand", default=None)
    q.add_argument("--resolve", default=None)

    q = sub.add_parser("changelog", help="文件变更台账：--file 查史 / --recent 近况")
    q.add_argument("--file", default=None)
    q.add_argument("--recent", type=int, default=0)

    q = sub.add_parser("merge",
                       help="跨会话提炼：多库全局并条（海马体自整理，count＝会话数）")
    q.add_argument("--lib", action="append", required=True, help="可多次给定")
    q.add_argument("--out", default="终账_合并.json")

    q = sub.add_parser("suspects",
                       help="疑似结构隔离区：收而不显，点开自主判定（不干扰正账）")
    q.add_argument("--lib", default=None, help="organize 产物 json（收集疑似族）")
    q.add_argument("--show", action="store_true", help="列隔离区现状")
    q.add_argument("--decide", default=None, help="段头族键（判定出口）")
    q.add_argument("--as", dest="verdict", default=None,
                   choices=["format", "noise", "content"], help="判定身份")
    q.add_argument("--note", default="", help="判定依据（留痕）")

    q = sub.add_parser("sweep",
                       help="全山巡检：每层自扫一条令（尺系/路由/台账/概念/隔离区）")
    q.add_argument("--registry", default=None, help="尺注册表 json（给了才巡尺系层）")

    q = sub.add_parser("audit",
                       help="仓宪法体检：逐向量查坐标/来源/联系/浮房（C1-C4）")
    q.add_argument("--store", required=True,
                   help="仓 json（items 结构，演示仓见 演示/ 目录）")
    q.add_argument("--registry", default=None, help="尺注册表 json（默认包内定稿）")
    q.add_argument("--radius", type=float, default=0.722)

    q = sub.add_parser("view",
                       help="活仓实时视图：读当下仓 json 刷仪表盘页（随整理更新）")
    q.add_argument("--store", required=True, help="仓 json 路径")
    q.add_argument("--out", default=None,
                   help="输出 html（默认仓同目录 仓视图_<名>.html）")
    q.add_argument("--registry", default=None, help="尺注册表 json（默认包内定稿）")

    q = sub.add_parser("nerve", help="神经信号层：用已登记尺与库的用法链"
                       "（通路列表/发射/传导史）")
    q.add_argument("signal", nargs="?", default="", help="信号名（空＝列通路）")
    q.add_argument("--direction", default="", help="direction_done 方向上下文")
    q.add_argument("--history", action="store_true", help="看最近传导记录")

    q = sub.add_parser("cards", help="经验牌层应用环：磁铁召回候选＋"
                       "应用写回（默认 dry-run，--apply 才记账）")
    q.add_argument("query", nargs="?", default="", help="现状/问题描述")
    q.add_argument("--layer", default=None,
                   help="牌层 json 路径（数据是你的资产，机制随包）")
    q.add_argument("--topk", type=int, default=3)
    q.add_argument("--apply", action="store_true",
                   help="把命中候选记为已应用（reality/count/last_hit）")

    q = sub.add_parser("sleep",
                       help="睡眠重放：高频遍历 N 轮整理（无缝衔接，毫秒级成本）")
    q.add_argument("--store", required=True,
                   help="整理仓 json（自动配对同目录 _生/_整 两仓）")
    q.add_argument("--rounds", type=int, default=10)
    q.add_argument("--registry", default=None, help="尺注册表 json（默认包内定稿）")

    q = sub.add_parser("consult",
                       help="调用分档路由：三引擎档位决定何时召海马体")
    q.add_argument("query", help="要咨询的话")
    q.add_argument("--store", required=True, help="整理仓 json")
    q.add_argument("--judge", action="store_true",
                   help="灰带启用判定肌肉（谱探上任，需 Ollama 在跑）")
    q.add_argument("--dims", default="none", choices=["auto", "none"],
                   help="auto＝临时决策预案：读查询坐标 top2 轴作优先"
                        "判定维度注入 judge（会话级，不落盘不进尺系）")

    q = sub.add_parser("export",
                       help="主动执行结果导出：整理仓→三引擎完整向量库")
    q.add_argument("--store", required=True, help="整理仓 json")
    q.add_argument("--out", required=True, help="完整向量库输出路径")
    q.add_argument("--judge", action="store_true",
                   help="刀口带条目用 0.5B 逐条裁有意义（需预热）")

    q = sub.add_parser("regrade",
                       help="尺身份定级：临时⇄长期（通用尺永不晋升降级）")
    q.add_argument("--name", required=True, help="尺名（注册表登记名）")
    q.add_argument("--to", required=True,
                   help="目标身份：longterm｜temporary")
    q.add_argument("--designed-by", default="",
                   help="长期条件①：大模型设计签名（模型名@日期）")
    q.add_argument("--std-vector", action="append", default=[],
                   help="长期条件②：标准向量/向量库参照路径（可多次）")
    q.add_argument("--auth", default="",
                   help="长期条件③：主人授权口令原文（须含【尺子登记授权】/"
                        "【海马体注册确认】/【自定义度量确认】之一）")
    q.add_argument("--registry", default=None, help="注册表 json")

    q = sub.add_parser("litwords",
                       help="词级多维文学尺与预置词库：952 词×9 尺，读词/读文本/自检")
    g_lw = q.add_mutually_exclusive_group()
    g_lw.add_argument("--list", action="store_true", help="列出词库与 9 把词级文学尺")
    g_lw.add_argument("--word", default=None, help="读一个词在 9 把词级尺上的读数")
    g_lw.add_argument("--text", default=None, help="读一段文字的逐词读数与维度聚合")
    g_lw.add_argument("--file", default=None, help="读一个 UTF-8 文本文件")
    g_lw.add_argument("--self-check", action="store_true", dest="lit_self_check",
                      help="复测词库/尺表/冻结指纹/读回一致性")
    q.add_argument("--no-rows", action="store_true", help="文本分析只输出聚合，不输出逐词明细")

    # 呈现层开关：默认只给结论（实证确立），--json 才吐全量证据
    for sp in sub.choices.values():
        sp.add_argument("--json", action="store_true",
                        help="输出完整 JSON（含 cos/distance/tan/band 等全部证据）")
    return p


def _default_registry() -> str:
    """注册表三候选（audit/view 共用）：全缺时返回首选让 load 显式炸，
    绝不静默空轴——空轴集会让检查器全员误报，比漏报更毒。
    真表按**实测非空**取：空壳文件存在≠有轴，0 条的注册表同毒（12-11 心
    脏实测抓到：02_内核/hippo1/registry 下空壳抢位致全员 C1 误报）。"""
    cands = [Path(__file__).resolve().parent / "registry" / "注册表_定稿.json",
             Path(__file__).resolve().parents[1] / "registry" / "注册表_定稿.json",
             Path(__file__).resolve().parents[2] / "06_通用尺"
             / "注册表_定稿.json",
             Path(__file__).resolve().parents[2] / "registry"
             / "注册表_定稿.json"]
    for x in cands:
        # FIX-PNT-1213：真表 schema 键是 rulers（registry.save 写 "rulers"），
        # 旧判定只看 entries→母体真表恒被跳过后回退到不存在的 cands[0]，
        # register 类命令无 --registry 必炸 FileNotFoundError（12-13 实测）。
        if x.is_file():
            _d = json.loads(x.read_text(encoding="utf-8"))
            if len(_d.get("rulers") or _d.get("entries") or []) > 0:
                return str(x)
    return str(cands[0])      # 全缺/全空→交 load 显式炸


def _top_dims(query: str, enc, n: int = 2) -> list:
    """临时决策预案：查询的两段式坐标 top-n 轴名（sin 最小者）。"""
    from math import sqrt
    from .registry import Registry as _R
    from .spec import RulerSpec as _RS
    from dataclasses import replace as _rp
    cand = []
    for base in (Path(__file__).resolve().parents[2] / "06_通用尺",
                 Path(__file__).resolve().parents[1] / "06_通用尺",
                 Path(__file__).resolve().parent / "registry"):
        p = base / "注册表_定稿.json"
        if p.is_file():
            cand.append(p)
            break
    if not cand:
        return []
    reg = _R.load(str(cand[0]), enc=enc)
    sv = enc.encode(query)
    scored = []
    for e in reg.entries.values():
        if e.role != "axis":
            continue
        sp = _rp(e.to_spec(), origin=None, anchor_fp=None,
                 encoder_fp=None)
        best = 9.9
        for lv, a in sp.anchors.items():
            av = enc.encode(a)
            den = (sum(x * x for x in sv) ** .5) * \
                  (sum(x * x for x in av) ** .5)
            c = (sum(x * y for x, y in zip(sv, av)) / den) \
                if den > 1e-12 else 0.0
            best = min(best, sqrt(max(0.0, 1.0 - c * c)))
        scored.append((best, sp.name))
    scored.sort()
    return [nm for _, nm in scored[:n]]

def _axis_ids(enc, registry=None) -> set:
    from .registry import Registry as _R
    ax = set()
    for x in ([registry] if registry else []) + [
            Path(__file__).resolve().parent / "registry" / "注册表_定稿.json",
            Path(__file__).resolve().parents[1] / "registry" / "注册表_定稿.json",
            Path(__file__).resolve().parents[2] / "06_通用尺"
            / "注册表_定稿.json",
            Path(__file__).resolve().parents[2] / "registry"
            / "注册表_定稿.json"]:
        p = Path(x) if not isinstance(x, Path) else x
        if not p.is_file():
            continue
        reg = _R.load(str(p), enc=enc)
        ax = {e.id for e in reg.entries.values() if e.role == "axis"}
        if ax:
            return ax
    raise SystemExit("[拒绝] 注册表三候选全空/全缺——空轴集误报比漏报毒，"
                     "显式炸（见仓宪法：registry 不静默空轴）")


def _temp_vectorlibs(res, args, specs, sem):
    """2026-12-15 夜（项目决定）：自动临时向量库——用户不知情也落盘。
    · 首执 `*_临时向量库_首执.json`：每个未分解/未过闸的 memory row 的 vec＋
      尽可能读出的 coords（给还没分解完的向量先占坐标，只读候选，不入正账）。
    · 首轮末 `*_临时向量库_首轮末.json`：第一轮整理成果（干净 cores 带 coords+vec）
      ＋被拦截的杂质/不合闸条目清单（shell/echo/lowcov/dup/exec 统计）。
    坐标读数走 semtable 定盘星＋同 registry 的 axis specs；不过闸、不写回任何正账。
    """
    import time
    from collections import Counter
    from .vector_store import OK_REALITY
    base = Path(args.out) if getattr(args, "out", None) else Path(args.file)
    stem, parent = base.stem, base.parent

    def coords_of(text):
        hit = {}
        for sp in specs:
            if getattr(sp, "role", "") != "axis":
                continue
            rr = read(text, sp, sem)
            if rr.get("level") is not None:
                hit[sp.id] = [rr["level"], round(rr["distance"], 4)]
        return hit

    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    entries, n_coord = [], 0
    for r in res.get("rows", []):
        disp = r.get("disp")
        if disp in ("shell", "echo"):
            continue
        t = (r.get("text") or "").strip()
        if len(t) < 2:
            continue
        c = coords_of(t)
        n_coord += 1 if c else 0
        entries.append({"text": t, "turn": r.get("turn"), "who": r.get("who"),
                        "disp": disp, "rid": r.get("rid"), "coords": c,
                        "vec": [round(float(x), 5) for x in sem.encode(t)]})
    p1 = parent / (stem + "_临时向量库_首执.json")
    doc1 = {"schema": "hippo1-temp-vectorlib/1.0", "stage": "first_execution",
            "created": stamp, "source": str(args.file), "encoder": sem.fp,
            "note": "未分解/未过闸临时向量库：rows→vec+尽量 coords；只读候选，不入正账",
            "n": len(entries), "with_coords": n_coord, "entries": entries}
    p1.write_text(json.dumps(doc1, ensure_ascii=False), encoding="utf-8")

    clean, blocked = [], []
    for c in res.get("cores", []):
        t = (c.get("text") or "").strip()
        cov = float(c.get("cov", 0) or 0)
        coords = coords_of(t)
        why = None
        if not coords:
            why = "G1无绝对坐标"
        elif cov < getattr(sem, "MIN_COVERAGE", 0.3):
            why = "G2低覆盖"
        elif c.get("reality") not in OK_REALITY:
            why = "G4非现实"
        if why:
            blocked.append({"rid": c.get("rid"), "reasons": why, "text": t[:120]})
        else:
            clean.append({"rid": c.get("rid"), "turn": c.get("turn"),
                          "who": c.get("who"), "kind": c.get("kind"),
                          "reality": c.get("reality"), "cov": cov,
                          "count": c.get("count"), "text": t, "coords": coords,
                          "vec": [round(float(x), 5) for x in sem.encode(t)]})
    imp = Counter(r.get("disp") for r in res.get("rows", [])
                  if r.get("disp") in ("shell", "echo", "lowcov", "dup",
                                       "exec", "block"))
    p2 = parent / (stem + "_临时向量库_首轮末.json")
    doc2 = {"schema": "hippo1-temp-vectorlib/1.0", "stage": "first_loop_end",
            "created": stamp, "source": str(args.file), "encoder": sem.fp,
            "note": "第一轮整理成果：干净 cores（带 coords+vec）＋拦截杂质清单；只读候选，未入正账",
            "clean_n": len(clean), "blocked_n": len(blocked),
            "impurities": dict(imp), "clean": clean, "blocked": blocked}
    p2.write_text(json.dumps(doc2, ensure_ascii=False), encoding="utf-8")
    return {"first_exec": {"path": str(p1), "n": len(entries),
                           "with_coords": n_coord},
            "first_loop_end": {"path": str(p2), "clean": len(clean),
                               "blocked": len(blocked),
                               "impurities": dict(imp)}}


def _main_impl(argv=None) -> int:
    args = build_parser().parse_args(argv)
    enc = _MAIN_ENC()   # 读数主链与仓 coords 同宇宙（sem）；顶层别名防函数级 import 遮蔽（12-12 实锤 UnboundLocal 修）

    def out(obj, text: str) -> None:
        """默认只给结论；`--json` 才吐全量证据（含 cos/tan/band 等）。"""
        if getattr(args, "json", False):
            _dump(obj)
        else:
            print(text)

    if args.cmd == "litwords":
        from . import litwords as _LW
        argv2 = []
        if args.list:
            argv2.append("--list")
        if args.word is not None:
            argv2 += ["--word", args.word]
        if args.text is not None:
            argv2 += ["--text", args.text]
        if args.file is not None:
            argv2 += ["--file", args.file]
        if args.lit_self_check:
            argv2.append("--self-check")
        if args.no_rows:
            argv2.append("--no-rows")
        if args.json:
            argv2.append("--json")
        return _LW.main(argv2)

    if args.cmd == "accept":
        res = gate_accept(_load(args.spec), enc, [_load(o) for o in args.others])
        out(res, report.brief_accept(res))
        # 退出码看"能不能发房间号"：A2 成梯不过只降级档内细分，不算尺不可用
        return 0 if res["usable"]["level"] else 2

    if args.cmd == "read":
        spec = _load(args.spec)
        router = EncoderRouter(args.encoder)
        readings = [read(t, spec, router) for t in args.text]
        out(readings, report.brief_read(readings, {spec.id: _label(spec)}))
        return 0

    if args.cmd == "rooms":
        specs = [_load(s) for s in args.spec]
        abs_path = str(Path(args.file).resolve())
        rows = Path(args.file).read_text(encoding="utf-8").splitlines()
        items = [{"text": r, "source": f"{abs_path}:{i}"}
                 for i, r in enumerate(rows, 1) if r.strip()]
        res = address(items, specs, EncoderRouter(args.encoder))
        out(res, report.brief_address(res, {s.id: _label(s) for s in specs}))
        return 0

    if args.cmd == "lookup":
        spec = _load(args.spec)
        p = Path(args.corpus)
        rows = [{"text": t, "source": f"{p.resolve()}:{i}"}
                for i, t in enumerate(
                    p.read_text(encoding="utf-8").splitlines(), 1) if t.strip()]
        res = address(rows, [spec], EncoderRouter(args.encoder))
        hits = lookup(res["records"], spec.id, args.level)
        obj = {"spec": spec.id, "level": args.level,
               "total": res["summary"]["total"],
               "hits": len(hits), "records": hits}
        out(obj, f"{spec.name} 第{args.level}档：{len(hits)} 条\n"
                 + "\n".join(f"  {h['text']}  ← {h.get('source') or ''}"
                             for h in hits))
        return 0

    if args.cmd == "house":
        specs = [_load(s) for s in args.spec]
        p = Path(args.file)
        rows = [{"text": t, "source": f"{p.resolve()}:{i}"}
                for i, t in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
                if t.strip()]
        tree = build_houses(rows, specs, enc,
                            max_depth=MAX_DEPTH if args.max_depth is None else args.max_depth)

        def brief(node: dict) -> dict:
            return {
                "house": node["id"], "parent": node["parent"], "depth": node["depth"],
                "specs": [s["id"] for s in node["specs"]],
                "summary": node["summary"],
                "settled": [{"text": r["text"][:24], "room_key": r.get("room_key"),
                             "rooms": r["rooms"], "housed_by": r.get("housed_by")}
                            for r in node["settled"]],
                "orphans": [r["text"][:24] for r in node["orphans"]],
                "children": [brief(c) for c in node["children"]],
            }

        obj = {"totals": tree["totals"], "policy": tree["policy"],
               "tree": brief(tree["root"])}
        t = tree["totals"]
        out(obj, f"房子 {t['houses']} 座 · 入住 {t['settled']} · 孤儿 {t['orphans']}\n"
                 + report.brief_house(tree["root"]))
        return 0

    if args.cmd == "register":
        axes = [_load(a) for a in args.axes]
        reg = Registry.load(args.registry, axes=axes, enc=enc)
        if axes and not reg.axes:
            reg.axes = axes
        spec = _load(args.spec)
        frame = args.frame or (ROOT_FRAME if args.owner == "common"
                               else f"personal:{spec.id}")
        res = reg.register(spec, name=args.name, concept=args.concept,
                           owner=args.owner, frame=frame)
        if res["ok"]:
            reg.save(args.registry)
            res["saved"] = str(args.registry)
        out(res, (f"已登记：{res['name']}（{res['id']}）→ {args.registry}"
                  if res["ok"] else f"拒绝登记：{res['name']} — {res['reason']}"))
        return 0 if res["ok"] else 2

    if args.cmd == "regrade":
        reg = Registry.load(args.registry or _default_registry(), enc=enc)
        res = reg.regrade(args.name, args.to,
                          designed_by=args.designed_by,
                          std_vectors=args.std_vector,
                          auth=args.auth,
                          base=str(Path(args.registry or
                                       _default_registry()).parent))
        if res["ok"]:
            reg.save(args.registry or _default_registry())
            res["saved"] = str(args.registry or _default_registry())
        if res["ok"]:
            human = (f"定级完成：{args.name} → "
                     f"{'长期尺' if args.to == 'longterm' else '临时尺'}")
        else:
            human = ("拒绝定级：" + str(res.get("why", "")) + " "
                     + "；".join(res.get("reasons", [])))
            if args.to == "longterm":
                human += ("\n（提示：长期尺登记须主人明文授权口令，"
                          "见 说明书/尺子体系权责说明.md）")
        out(res, human)
        return 0 if res["ok"] else 2

    if args.cmd == "registry":
        reg = Registry.load(args.registry, enc=enc)
        if args.call:
            en = reg.call(args.call)
            obj = {"found": en is not None, "query": args.call,
                   "entry": asdict(en) if en else None}
            out(obj, report.brief_registry(reg, only=args.call))
            return 0 if en else 4
        obj = {"schema": SCHEMA, "axes": [a.id for a in reg.axes],
               "count": len(reg.entries),
               "rulers": [{"id": e.id, "name": e.name, "concept": e.concept,
                           "role": e.role, "owner": e.owner, "frame": e.frame,
                           "coord_id": e.coord_id,
                           "distinguishable_by": e.distinguishable_by}
                          for e in reg.entries.values()]}
        out(obj, report.brief_registry(reg))
        return 0

    if args.cmd == "route":
        reg = Registry.load(args.registry, enc=EncoderRouter(args.encoder))
        results = [reg.route(t) for t in args.text]
        out(results, "\n".join(report.brief_route(r) for r in results))
        return 0

    if args.cmd == "activity":
        specs = [_load(s) for s in args.spec]
        p = Path(args.file)
        lines = p.read_text(encoding="utf-8").splitlines()
        texts = [t for t in lines if t.strip()]
        items = [{"text": t, "source": f"{p.resolve()}:{i}"}
                 for i, t in enumerate(lines, 1) if t.strip()]
        labels = {s.id: _label(s) for s in specs}
        addr = address(items, specs, enc)
        rel = relate(specs, texts, enc)
        infs = [infer(r, labels) for r in addr["records"]]
        sm = smelt(addr["records"], min_support=args.min_support, enc=enc)
        obj = {"address_summary": addr["summary"], "relate": rel,
               "infer": infs, "smelt": sm}
        out(obj, report.brief_activity(rel, infs, sm))
        return 0

    if args.cmd == "freeze":
        spec = _load(args.spec)
        data = json.loads(Path(args.spec).read_text(encoding="utf-8"))
        out = {"spec": str(args.spec), "changed": []}
        if args.origin:
            ctr = spec.center(enc)
            if not ctr:
                raise SystemExit("[拒绝] 极轴退化，定不出原点")
            data["origin"] = [round(float(x), 6) for x in ctr]
            out["changed"].append(f"origin（{len(ctr)} 维，{spec.origin_mode()}→frozen）")
            spec = RulerSpec.from_json(data)
        if args.fingerprint:
            data["anchor_fp"] = spec.fingerprint(enc)
            data["encoder_fp"] = enc.fp
            out["changed"].append(f"anchor_fp={data['anchor_fp']}（encoder={enc.fp}）")
            spec = RulerSpec.from_json(data)
        if out["changed"]:
            Path(args.spec).write_text(
                json.dumps(spec.to_json(), ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8")
        out["coord_id"] = {"encoder": enc.fp, "anchor": spec.fingerprint(enc),
                           "origin": f"{spec.origin_mode()}:{spec.origin_fp(enc)}"}
        _dump(out)
        return 0

    if args.cmd == "langcheck":
        texts = list(args.text or [])
        if args.spec:
            spec = _load(args.spec)
            texts += [spec.anchors[l] for l in spec.levels()]
        if not texts:
            raise SystemExit("[拒绝] 需要 --spec 或 --text")
        reports = [invariant_report(t, enc) for t in texts]
        bad = [r for r in reports if not r["ok"]]
        _dump({"ok": not bad, "checked": len(texts),
               "violations": [b["violations"] for b in bad]})
        return 0 if not bad else 3

    # ── 整理层五命令（v1.21）──
    if args.cmd == "organize":
        from dataclasses import replace as _rep
        from .organize import organize as _org
        from .semtable import BuiltinSemEncoder
        p = Path(args.file)
        raw = p.read_bytes()
        if p.suffix == ".zstd":
            try:
                import zstandard
            except ImportError:
                raise SystemExit("[拒绝] zstd 档案需可选依赖：pip install zstandard")
            raw = zstandard.ZstdDecompressor().stream_reader(
                open(p, "rb")).read()
        reg = Registry.load(args.registry, enc=enc)
        specs = [_rep(e.to_spec(), origin=None, anchor_fp=None,
                      encoder_fp=None) for e in reg.entries.values()]
        sem = BuiltinSemEncoder()
        old = {}
        if getattr(args, "status", None):
            sd = json.loads(Path(args.status).read_text(encoding="utf-8"))
            for c in (sd.get("cores") or sd if isinstance(sd, list)
                      else sd.get("cores", [])):
                old[c["text"][:60]] = c.get("status", "未审")
        res = _org(raw, sem, specs, read, old)
        n = len(res["cores"])
        land = sum(1 for c in res["cores"] if c["land"])
        from collections import Counter
        re_cnt = Counter(c["reality"] for c in res["cores"])
        if args.out:
            Path(args.out).write_text(json.dumps(
                {"rows": res["rows"], "cores": res["cores"]},
                ensure_ascii=False), encoding="utf-8")
            from .changelog import safe_log
            safe_log(args.out, "rebuild", f"organize {n} 条",
                     "script:cli.organize")
        # 2026-12-15 夜：第一次执行＋第一轮末尾自动落临时向量库（用户不知情也有）
        try:
            tl = _temp_vectorlibs(res, args, specs, sem)
            tl_line = (f"\n临时向量库: 首执 {tl['first_exec']['n']} 条"
                       f"(有坐标 {tl['first_exec']['with_coords']})"
                       f" | 首轮末 干净 {tl['first_loop_end']['clean']}"
                       f" 拦 {tl['first_loop_end']['blocked']}"
                       f" | 杂质 {sum(tl['first_loop_end']['impurities'].values())}"
                       f"\n  {tl['first_exec']['path']}"
                       f"\n  {tl['first_loop_end']['path']}")
        except Exception as e:
            tl_line = f"\n临时向量库落盘失败: {type(e).__name__}: {e}"
        out(res, f"整理完成：{n} 条记忆 · 落位 {land}"
                 f"（{land * 100 // max(1, n)}%） · fiction_mode="
                 f"{'是' if res['fiction_mode'] else '否'}\n"
                 f"现实分布: " + " · ".join(f"{k}{v}" for k, v in
                                           re_cnt.most_common())
                 + (f"\n已落盘 {args.out}" if args.out else "") + tl_line)
        return 0

    if args.cmd == "sentinel":
        from .sentinel import check as _chk, verdict as _vd
        data = json.loads(Path(args.lib).read_text(encoding="utf-8"))
        from .semtable import BuiltinSemEncoder
        if getattr(args, "apply", None):
            rev = json.loads(Path(args.apply).read_text(encoding="utf-8"))
            byrid = {c["rid"]: c for c in data["cores"]}
            done = 0
            for r in rev:
                c = byrid.get(r.get("rid"))
                if c and r.get("status"):
                    c["status"] = r["status"]
                    if r.get("note"):
                        c["note"] = r["note"]
                    done += 1
            Path(args.lib).write_text(json.dumps(data, ensure_ascii=False),
                                      encoding="utf-8")
            from .changelog import safe_log
            safe_log(args.lib, "update", f"审查回写 {done} 条",
                     "script:cli.sentinel")
            print(f"人审回写完成：{done} 条 status 已入 {args.lib}")
            return 0
        rep = _chk(data["rows"], data["cores"], BuiltinSemEncoder())
        out(rep, _vd(rep))
        return 0

    if args.cmd == "concepts":
        from .concepts import ConceptRegistry
        cr = ConceptRegistry()
        if args.resolve:
            hits = cr.resolve(args.resolve)
            out(hits, ("命中概念: " + "、".join(hits)) if hits else "无命中")
        elif args.expand:
            con = cr.expand(args.expand)
            out(con, json.dumps(con, ensure_ascii=False, indent=1)
                if con else f"无此概念：{args.expand}")
            return 0 if con else 4
        else:
            from collections import Counter as _C
            kinds = _C(c.get("kind", "custom") for c in cr.concepts)
            out(cr.concepts, f"概念 {len(cr.concepts)} 个 · "
                + " · ".join(f"{k}{v}" for k, v in kinds.items()) + "\n"
                + "\n".join(f"  ⟨{c['concept']}⟩ {c.get('kind','custom')}"
                            f"·[{c.get('thread','')}] "
                            f"{c.get('definition','')[:40]}"
                            for c in cr.concepts))
        return 0

    if args.cmd == "changelog":
        from .changelog import history
        if args.file:
            hst = history(file=args.file)
            out(hst, f"{args.file}：{len(hst)} 次在册变更\n"
                     + "\n".join(f"  {e['time']} [{e['op']}] "
                                 f"{e.get('actor','')} {e.get('thread','')}"
                                 for e in hst[-10:]))
        else:
            hst = history()
            out(hst, f"台账共 {len(hst)} 条")
        return 0

    if args.cmd == "merge":
        from .crossmerge import merge as _m
        libs = {}
        for i, lp in enumerate(args.lib):
            data = json.loads(Path(lp).read_text(encoding="utf-8"))
            libs[Path(lp).stem] = data.get("cores", data)
        led = _m(libs)
        Path(args.out).write_text(json.dumps(led, ensure_ascii=False,
                                             indent=1), encoding="utf-8")
        from .changelog import safe_log
        safe_log(args.out, "rebuild",
                 f"merge {led['stats']['before']}→{led['stats']['after']}",
                 "script:cli.merge")
        s = led["stats"]
        out(led, f"跨会话提炼：{s['before']} 条 → {s['after']} 条真记忆"
                 f"（{s['sessions']} 个来源，冗余 {s['before'] - s['after']}）"
                 f"\n已落盘 {args.out}")
        return 0

    if args.cmd == "audit":
        from .vector_store import audit_items as _ai
        d = json.loads(Path(args.store).read_text(encoding="utf-8"))
        items = d["items"] if isinstance(d, dict) and "items" in d else d
        ax = _axis_ids(enc, args.registry)
        rep = _ai(items, ax, radius=args.radius)
        lines = [f"条目 {rep['n']}｜违宪 {rep['n_viol']} 条"] + [
            f"  ✗ {'/'.join(v['viol'])}：{v['text']}" for v in rep["violations"]]
        out(rep, "\n".join(lines))
        return 0 if rep["n_viol"] == 0 else 1

    if args.cmd == "view":
        from .view import store_html as _sh
        ax = _axis_ids(enc, args.registry)
        res = _sh(args.store, out_path=args.out, axis_ids=ax)
        out(res, f"活视图刷新 ✓ {res['out']}\n"
                 f"正账 {res['entries']}｜候处 {res.get('held', 0)}｜"
                 f"会话 {res['sessions']}｜违宪 {res['violations']}｜"
                 f"哨兵样本 {res.get('sentinel', 0)}")
        return 0

    if args.cmd == "export":
        from .vector_store import VectorStore as _VS3
        from .semtable import BuiltinSemEncoder as _BS3
        p = Path(args.store)
        mate = p.with_name(p.name.replace("_整", "_生"))
        vs = _VS3(mate if mate.is_file() else p, p, enc, _BS3())
        ask = None
        if args.judge:
            from . import judge_muscle as _JM
            ask = _JM.muscle()   # 探活＋3正3负全过才给
            if ask is None:
                pr = _JM.LAST_PROBE
                why = (f"探针 {pr.get('n', 0)}/6，错判 {pr.get('wrong')}" if pr else "ollama 未探活")
                print(f"⚠ 判定肌肉未就位（{why}）——灰带如实交人 gear5")
        res = vs.export_full(args.out, judge=ask)
        out(res, f"完整向量库导出 ✓ {res['out']}｜{res['n']} 条｜"
                 f"0.5B 裁 {res['n_judged']} 条")
        return 0

    if args.cmd == "consult":
        from .consult import consult as _cc
        from .vector_store import VectorStore as _VS2
        from .semtable import BuiltinSemEncoder as _BS
        p = Path(args.store)
        mate = p.with_name(p.name.replace("_整", "_生"))
        # 2026-12-15 修：吸附层磁铁接入（文档[1] AutoConfig 探测定引擎：
        # ollama embedding → 本地 ONNX → 云端 → builtin-sem 保底）；
        # 坐标层定盘星仍由 consult 的 sem=BuiltinSemEncoder() 单独持有。
        try:
            from .vectorlib import AutoConfig as _AC
            _pkg = Path(__file__).resolve().parent.parent
            _ve = _AC(_pkg / ".hippo_work" / "vector_engine.json", _pkg).engine()
        except Exception:
            _ve = enc
        vs = _VS2(mate if mate.is_file() else p, p, _ve, _BS())
        ask = None
        if args.judge:
            from . import judge_muscle as _JM
            base = _JM.muscle()   # 谱探＋多数决探针全过才给
            if base is None:
                pr = _JM.LAST_PROBE
                why = (f"探针轨迹 {pr.get('tried')}" if pr
                       else "ollama 未探活")
                print(f"⚠ 判定肌肉未就位（{why}）——灰带如实交人 gear5")
            elif getattr(args, "dims", "none") == "auto":
                dims = _top_dims(args.query, _BS())
                if dims:
                    print(f"⚠ 临时决策预案：优先维度 {dims}"
                          f"（会话级，不落盘不进尺系）")
                ask = (lambda p, _b=base, _d=dims:
                       _b(p + _JM.dims_note(_d)))
            else:
                ask = base
        res = _cc(args.query, vs, ollama_ask=ask)
        lines = [f"档位 gear{res['gear']}｜{res['verdict']}"
                 f"｜{res['ms']}ms"] + [
            f"  ≤{t[0]}（n {t[1]} s {t[2]} 源 {t[3]}）"
            for t in res.get("raw_top", [])]
        out(res, "\n".join(lines))
        return 0

    if args.cmd == "nerve":
        from .nerve_signals import SIGNALS, fire, history
        if args.history or not args.signal:
            if not SIGNALS:
                print("（无已挂神经通路——脚本层 import nerve_wiring 即挂链）")
            for k, v in SIGNALS.items():
                print(f"  {k}: " + " → ".join(s[0] for s in v))
            for h in history(args.signal, 5):
                print(" ", h["at"], h["signal"],
                      "✓" if h["ok"] else "✗断链",
                      "→".join(s["step"] for s in h["steps"]))
            return 0
        r = fire(args.signal, {"direction": args.direction})
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 0 if r["ok"] else 1

    if args.cmd == "cards":
        from . import card_layer as CL
        from .embed_engine import OnnxEmbedEncoder
        layer_p = args.layer or (Path(__file__).resolve().parent.parent
                                 / ".hippo_work" / "cards.json")
        layer = CL.load(layer_p)
        if not layer.get("cards"):
            print(f"牌层为空或不存在：{layer_p}（--layer 指你自己的牌层）")
            return 1
        if not args.query:
            n_applied = sum(1 for c in layer["cards"].values()
                            if c.get("reality") == "已应用")
            print(f"牌层 {layer_p}：{len(layer['cards'])} 张 · "
                  f"已应用 {n_applied} · 待应用 "
                  f"{len(layer['cards']) - n_applied}")
            return 0
        try:
            m = OnnxEmbedEncoder("bge-small-zh")
        except Exception:  # noqa: BLE001
            print("磁铁不可用：cards 召回需 bge-small-zh（fetch 一次）")
            return 1
        rows = CL.hit(layer, args.query, m, args.topk)
        print(f"牌层召回候选 top{len(rows)}（磁铁报而不裁，采信回牌原文）：")
        for sc, cid, c in rows:
            print(f"  [{sc:.3f}] {cid} {c.get('牌', '')[:60]}"
                  f" ｜ reality={c.get('reality', '?')}"
                  f" 用过{c.get('apply_count', 0)}次")
        if args.apply:
            changed = CL.mark(layer, [cid for _, cid, _ in rows])
            CL.save(layer_p, layer)
            print("应用写回:", changed)
        else:
            print("（dry-run：加 --apply 才写回应用记录）")
        return 0

    if args.cmd == "sleep":
        ax = _axis_ids(enc, getattr(args, "registry", None))
        if not ax:
            raise SystemExit("[拒跑] 零轴配置不睡眠——空轴集比漏报更毒（仓宪法）")
        from .vector_store import VectorStore as _VS
        from .registry import Registry as _R
        from .semtable import BuiltinSemEncoder
        from .replay import HippoIndex as _HI, LinkStore as _LS
        from dataclasses import replace as _rep
        p = Path(args.store)
        mate = p.with_name(p.name.replace("_整", "_生"))
        if mate == p or not mate.is_file():
            print(f"✗ 找不到配对生仓：{mate}（sleep 需要两仓同目录）")
            return 2
        reg = _R.load(args.registry or _default_registry(), enc=enc)
        specs = [_rep(e.to_spec(), origin=None, anchor_fp=None,
                      encoder_fp=None, radius=0.722)
                 for e in reg.entries.values()]
        sem = BuiltinSemEncoder()
        vs = _VS(mate, p, enc, sem, specs=specs)
        res = vs.sleep(args.rounds)
        vs.save()
        # 2026-12-15 修：VectorStore.sleep 只重复过闸，不算高频遍历消化。
        # 真重放＝HippoIndex.sleep：矩阵定房 + LinkStore 关系计数成熟（mature≥3）。
        replay = None
        texts = list(vs.tidy.data)
        if texts:
            links_p = p.with_name(p.stem + "_links.json")
            links = _LS(links_p)
            idx = _HI([sp for sp in specs if sp.role == "axis"], sem, margin=0.03)
            replay = idx.sleep(texts, links, rounds=args.rounds)
            links.save()
            replay.update({"links_file": str(links_p),
                           "links_total": len(links.links),
                           "mature": len(links.mature(3))})
        res["replay"] = replay
        out(res, f"睡眠重放 ✓ {res['rounds']} 轮 · {res['seconds']}s｜"
                 f"全量巡检 {res['full_audits']} 次｜"
                 f"终态 生{res['stats']['生仓']} 整{res['stats']['整理仓']}"
                 + (f"｜真重放 房{replay['rooms']} 对{replay['pairs']} 成熟{replay['mature']}"
                    if replay else "｜真重放（整理仓空，无）"))
        return 0

    if args.cmd == "sweep":
        from .sweep import patrol, verdict as _vd
        rep = patrol(args.registry)
        out(rep, _vd(rep) + "\n" + "\n".join(
            f"  [{'✓' if r.get('ok') else '✗'}] {r['层']}"
            f"·{r.get('在册', r.get('对账文件', ''))}"
            + (f" → {r['note']}" if r.get("note") else "")
            + (f" · " + "；".join(map(str, r["findings"][:4]))
               if r.get("findings") else "")
            for r in rep))
        return 0 if all(r.get("ok") for r in rep) else 5

    if args.cmd == "suspects":
        from . import suspects as SUS
        if args.lib:
            data = json.loads(Path(args.lib).read_text(encoding="utf-8"))
            from .semtable import BuiltinSemEncoder
            got = SUS.collect(data["rows"], sem=BuiltinSemEncoder())
            saved = SUS.save(got)
            out(got, f"疑似结构收集：{len(got)} 族入隔离区"
                     f"（收而不显，不碰正账）→ {saved.name}")
            for s in got[:8]:
                print(f"  [{s['kind']}] 轮{s['turns']} 比{s['ratio']} "
                      f"变体{s['variants']} 「{s['sample'][:36]}」")
            return 0
        if args.decide:
            res = SUS.decide(args.decide, args.verdict, args.note)
            out(res, f"判定留痕：{args.decide[:20]} → {args.verdict}"
                     f"（{args.note or '无注'}）")
            return 0
        data = json.loads(SUS.DEFAULT_LIB.read_text(encoding="utf-8")) \
            if SUS.DEFAULT_LIB.is_file() else {"suspects": [], "decided": []}
        out(data, f"隔离区在案 {len(data['suspects'])} 族（待判）· "
                  f"已判 {len(data['decided'])} 族\n"
                  + "\n".join(f"  [{s['kind']}] {s['head'][:24]} "
                              f"轮{s['turns']} 比{s['ratio']} "
                              f"「{s['sample'][:30]}」"
                              for s in data["suspects"][:10]))
        return 0

    return 1


def _auto_temp_runtime(args):
    """2026-12-15 夜（项目决定）：正交脚本统一临时向量库。

    每个独立命令执行完（organize 除外——它另有首执/首轮末两份专门库），
    把本次触及的记忆文本写进统一滚动临时库：
      <HIPPO_HOME|内核目录>/.hippo_work/临时向量库.jsonl
    每条记录＝一次命令的临时向量快照（cmd/time/encoder/n/with_coords/entries[text,vec,coords]）。
    只是只读候选，不入正账；读不出的坐标留空不硬塞。
    """
    cmd = getattr(args, "cmd", "")
    if not cmd or cmd == "organize":
        return
    import os as _os
    import time as _t
    from dataclasses import replace as _rep
    from .semtable import BuiltinSemEncoder as _BS
    texts = []

    def add(t):
        if isinstance(t, str):
            t = t.strip()
            if t and len(t) <= 2000:
                texts.append(t)

    for key in ("text", "query", "name", "concept"):
        v = getattr(args, key, None)
        if isinstance(v, list):
            for x in v:
                add(x if isinstance(x, str) else str(x))
        elif isinstance(v, str):
            add(v)

    def _lines(path):
        try:
            p = Path(path)
            if not p.is_file() or p.suffix == ".zstd":
                return []
            raw = p.read_bytes()
            if raw[:4] == b"\x28\xb5\x2f\xfd":
                return []
            return raw.decode("utf-8", "replace").splitlines()
        except Exception:
            return []

    for key in ("file", "corpus"):
        p = getattr(args, key, None)
        if isinstance(p, str) and p:
            for ln in _lines(p):
                if ln.strip() and not ln.lstrip().startswith("{"):
                    add(ln)
    sv = getattr(args, "spec", None)
    sp_files = sv if isinstance(sv, (list, tuple)) else ([sv] if sv else [])
    for spf in sp_files:
        try:
            if isinstance(spf, str) and Path(spf).is_file():
                j = json.loads(Path(spf).read_text(encoding="utf-8"))
                for v in (j.get("anchors") or {}).values():
                    add(str(v))
        except Exception:
            pass
    lv = getattr(args, "lib", None)
    libs = lv if isinstance(lv, (list, tuple)) else ([lv] if lv else [])
    for lp in libs:
        try:
            if isinstance(lp, str) and Path(lp).is_file():
                j = json.loads(Path(lp).read_text(encoding="utf-8"))
                if isinstance(j, dict):
                    for c in (j.get("cores") or []):
                        if isinstance(c, dict):
                            add(str(c.get("text", "")))
                    if isinstance(j.get("items"), dict):
                        for k in list(j["items"])[:200]:
                            add(k)
        except Exception:
            pass
    st = getattr(args, "store", None)
    if isinstance(st, str) and Path(st).is_file():
        try:
            j = json.loads(Path(st).read_text(encoding="utf-8"))
            it = j.get("items") if isinstance(j, dict) else None
            if isinstance(it, dict):
                for k in list(it)[:300]:
                    add(k)
        except Exception:
            pass
    seen, uniq = set(), []
    for t in texts:
        if t not in seen:
            seen.add(t)
            uniq.append(t)
    uniq = uniq[:300]
    if not uniq:
        return
    sem = _BS()
    specs = []
    try:
        reg_p = getattr(args, "registry", None) or _default_registry()
        reg = Registry.load(str(reg_p), enc=sem)
        specs = [_rep(e.to_spec(), origin=None, anchor_fp=None, encoder_fp=None)
                 for e in reg.entries.values() if e.role == "axis"]
    except BaseException:
        specs = []
    entries, nc = [], 0
    for t in uniq:
        coords = {}
        for sp in specs:
            try:
                rr = read(t, sp, sem)
                if rr.get("level") is not None:
                    coords[sp.id] = [rr["level"], round(rr["distance"], 4)]
            except Exception:
                pass
        if coords:
            nc += 1
        entries.append({"text": t,
                        "vec": [round(float(x), 5) for x in sem.encode(t)],
                        "coords": coords})
    base = Path(_os.environ.get("HIPPO_HOME")
                or Path(__file__).resolve().parent.parent)
    d = base / ".hippo_work"
    d.mkdir(parents=True, exist_ok=True)
    rec = {"schema": "hippo1-temp-runtime/1.0",
           "at": _t.strftime("%Y-%m-%d %H:%M:%S"), "cmd": cmd,
           "stage": "command_temp_vectorlib", "encoder": sem.fp,
           "n": len(entries), "with_coords": nc, "entries": entries}
    with open(d / "临时向量库.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def main(argv=None) -> int:
    raw = list(sys.argv[1:]) if argv is None else list(argv)
    try:
        rc = _main_impl(raw)
    except EncoderRouteError as exc:
        print(f"[编码器路由拒绝] {exc}", file=sys.stderr)
        rc = 2
    finally:
        if not any(x in ("-h", "--help") for x in raw):
            try:
                _auto_temp_runtime(build_parser().parse_args(raw))
            except BaseException:
                pass
    return rc


if __name__ == "__main__":
    sys.exit(main())
