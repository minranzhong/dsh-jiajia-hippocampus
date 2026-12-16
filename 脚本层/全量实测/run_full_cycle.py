# -*- coding: utf-8 -*-
"""全量功能参照脚本 · 一次跑完「会话档案 → 整理 → 并条 → 建仓过闸 → N 轮睡眠重放 → 全功能检查 → 向量抽样」。

出处：2026-12-15 全功能实测（150 份会话、1000 轮睡眠重放）的驱动器整理版。
读数与口径见 说明书/全功能实测成绩_2026-12-15.md。
本脚本只做“参照怎么跑通整条链”，不修改任何算法、不改定稿注册表、不写母体仓。

用法（在包根目录或任意目录均可；包根由脚本位置自动推出）：
    python 脚本层/全量实测/run_full_cycle.py --sessions <会话目录> --out <输出目录>
    python 脚本层/全量实测/run_full_cycle.py --sessions <会话目录> --out <输出目录> --rounds 1000 --limit 0
    # 先小规模冒烟：
    python 脚本层/全量实测/run_full_cycle.py --sessions <会话目录> --out <输出目录> --rounds 3 --limit 2

参数：
    --sessions DIR   会话来源目录（递归找 *.jsonl.zstd；也可是别的 --pattern）
    --out DIR        唯一写入目录（必须在包外；脚本拒绝把 --out 指进包内）
    --rounds N       睡眠重放轮数，默认 1000
    --limit N        只取前 N 份会话（0＝全量）；冒烟用
    --pattern NAME   会话文件名模式，默认 *.jsonl.zstd
    --seed N         向量抽样随机种子，默认 20261215（抽 30 条）
    --cards-layer P  可选：你自己的经验牌层 json（cards dry-run 用）；不给则用空壳模板
    --consult-query Q 可多次给定：要做的 consult 检查句；不给用三条中性示例

纪律：
    * 所有产物（语料快照/整理产物/仓/账目/临时文件）一律写进 --out；HIPPO_HOME 也指向它。
    * 定稿注册表 06_通用尺/注册表_定稿.json 只读；会话原文件只复制不改。
    * 各步退出码原样记账：审计/验收/巡检的“闸声”非零不算脚本失败；只有驱动异常才让脚本非零退出。
    * 跨平台（Windows 命令行长度限制）：merge 全量走 `hippo1.crossmerge.merge` API；
      `merge` CLI 另用 2 库短命令验证通路。
"""
from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import subprocess
import sys
import time
from pathlib import Path

PKG = Path(__file__).resolve().parents[2]          # 本件住 脚本层/全量实测/ → 包根
REG = PKG / "06_通用尺" / "注册表_定稿.json"
SAMPLE = PKG / "样本" / "尺系样本"
PY = sys.executable

try:  # Windows 控制台默认 GBK 时避免打印 ✓/中文报错
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def now() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


class Run:
    def __init__(self, a):
        self.out = Path(a.out).resolve()
        self.snap = self.out / "语料快照"
        self.org = self.out / "仓" / "整理产物"
        self.ledger_path = self.out / "账目" / "全功能实测_账.json"
        self.progress = self.out / "账目" / "进度.log"
        self.ledger = {"started": now(), "steps": []}
        self.a = a
        self.env = {**os.environ, "PYTHONPATH": str(PKG), "PYTHONIOENCODING": "utf-8",
                    "PYTHONUTF8": "1", "HIPPO_HOME": str(self.out)}
        self.t_wall = time.time()

    # ── 记账 ──────────────────────────────────────────────
    def log(self, msg):
        line = f"[{time.strftime('%H:%M:%S')}] {msg}"
        print(line, flush=True)
        try:
            with open(self.progress, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:
            pass

    def save(self):
        self.ledger["updated"] = now()
        self.ledger_path.write_text(json.dumps(self.ledger, ensure_ascii=False, indent=1),
                                    encoding="utf-8")

    def rec(self, step, res, note=""):
        row = {"step": step, "exit": res["exit"], "secs": res["secs"],
               "first": res.get("first", ""), "last": res.get("last", ""), "note": note}
        self.ledger["steps"].append(row)
        self.save()
        self.log(f"[step] {step} exit={res['exit']} {res['secs']}s :: {row['first'][:100]}")
        return row

    # ── 子进程：永远是包内 hippo1.cli（等效开发树里同 hash 的内核） ──
    def cli(self, args, timeout=None, exe=None):
        t0 = time.time()
        cmd = ([PY, "-m", "hippo1.cli", *args] if exe is None else [PY, str(exe), *args])
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=self.env, cwd=str(PKG), timeout=timeout)
        out = (r.stdout or "").strip()
        err = (r.stderr or "").strip()
        lines = out.splitlines() or err.splitlines() or [""]
        return {"exit": r.returncode, "secs": round(time.time() - t0, 2),
                "first": lines[0][:200], "last": lines[-1][:240],
                "out": out, "err": err}

    def q(self, step, args, timeout=None, exe=None, note=""):
        r = self.cli(args, timeout=timeout, exe=exe)
        self.rec(step, r, note=note)
        return r

    # ── A：语料快照 ────────────────────────────────────────
    def stage_snapshot(self):
        src = Path(self.a.sessions).resolve()
        files = sorted(f for f in src.rglob(self.a.pattern)
                       if self.out not in f.parents and "__pycache__" not in f.parts)
        if self.a.limit and self.a.limit > 0:
            files = files[:self.a.limit]
        t0 = time.time()
        snaps, total = [], 0
        for i, f in enumerate(files, 1):
            dst = self.snap / f"{i:03d}_{f.name[:110]}"
            shutil.copy2(f, dst)
            snaps.append(dst)
            total += f.stat().st_size
        secs = round(time.time() - t0, 2)
        self.ledger["corpus"] = {"count": len(snaps), "source_bytes": total, "snapshot_secs": secs}
        self.save()
        self.log(f"[A] 语料快照：{len(snaps)} 份 / {total/1e6:.1f}MB 压缩源（{secs}s）")
        return snaps

    # ── B：organize 全量 ───────────────────────────────────
    def stage_organize(self, snaps):
        fails, rows, cores = [], 0, 0
        t0 = time.time()
        for i, f in enumerate(snaps, 1):
            outj = self.org / f"org_{i:03d}_{f.name.split('_', 1)[-1][:40]}.json"
            if outj.exists():
                outj.unlink()
            r = subprocess.run([PY, "-m", "hippo1.cli", "organize", "--file", str(f),
                                "--registry", str(REG), "--out", str(outj)],
                               capture_output=True, text=True, encoding="utf-8",
                               errors="replace", env=self.env, cwd=str(PKG))
            if r.returncode != 0 or not outj.is_file():
                fails.append({"file": f.name, "exit": r.returncode,
                              "err": (r.stderr or r.stdout or "")[-240:]})
                continue
            try:
                d = json.loads(outj.read_text(encoding="utf-8"))
                rows += len(d.get("rows", []))
                cores += len(d.get("cores", []))
            except Exception as e:  # noqa: BLE001
                fails.append({"file": f.name, "error": str(e)[:200]})
            if i % 5 == 0 or i == len(snaps):
                self.log(f"[B] organize {i}/{len(snaps)} fail={len(fails)} rows={rows} cores={cores} {time.time()-t0:.0f}s")
        secs = round(time.time() - t0, 1)
        self.ledger["organize"] = {"archives": len(snaps), "fail": len(fails),
                                   "fail_list": fails[:20], "rows": rows,
                                   "cores": cores, "secs": secs}
        self.save()
        self.log(f"[B] organize 完成：{len(snaps)} 档 失败 {len(fails)} rows={rows} cores={cores} {secs}s")
        return rows, cores, len(fails)

    # ── C：merge（API 全量；CLI 2 库验通路） ──────────────
    def stage_merge(self):
        sys.path.insert(0, str(PKG))
        from hippo1.crossmerge import merge as _merge
        libs = sorted(p for p in self.org.glob("org_*.json") if "临时向量库" not in p.name)
        libs_ok, load_fail = {}, []
        for lp in libs:
            try:
                d = json.loads(lp.read_text(encoding="utf-8"))
                libs_ok[lp.stem] = d.get("cores", d)
            except Exception as e:  # noqa: BLE001
                load_fail.append({"lib": lp.name, "err": str(e)[:100]})
        t0 = time.time()
        led = _merge(libs_ok)
        merged = self.out / "仓" / "终账_合并.json"
        merged.write_text(json.dumps(led, ensure_ascii=False, indent=1), encoding="utf-8")
        s = led.get("stats", {})
        res = {"exit": 0, "secs": round(time.time() - t0, 2),
               "first": (f"跨会话提炼：{s.get('before')} 条 → {s.get('after')} 条真记忆"
                         f"（{s.get('sessions')} 个来源，冗余 {s.get('before', 0) - s.get('after', 0)}）"),
               "last": ""}
        self.rec("C merge 跨会话提炼(API 全量，避 Windows 命令行长度限制)", res,
                 note=f"libs={len(libs)} load_fail={len(load_fail)}")
        if len(libs) >= 2:
            self.q("C2 merge CLI(2库短命令实测)",
                   ["merge", "--lib", str(libs[0]), "--lib", str(libs[1]),
                    "--out", str(self.out / "仓" / "终账_合并_CLI2库.json")])
        raw = led.get("items", [])
        items = ([{"text": k, **(v or {})} for k, v in raw.items()]
                 if isinstance(raw, dict) else raw)
        self.ledger["merge"] = {"libs": len(libs), "items": len(items)}
        self.save()
        self.log(f"[C] merge 产物 items={len(items)}")
        return items

    # ── D：真实数据建 VectorStore（生/整仓，过出口闸） ─────
    def stage_store(self, items):
        sys.path.insert(0, str(PKG))
        from dataclasses import replace
        from hippo1 import BuiltinSemEncoder, NGramEncoder, Registry
        from hippo1.vector_store import VectorStore
        ngr, sem = NGramEncoder(), BuiltinSemEncoder()
        reg = Registry.load(str(REG), enc=ngr)
        axes = [replace(e.to_spec(), origin=None, anchor_fp=None, encoder_fp=None, radius=0.722)
                for e in reg.entries.values() if e.role == "axis"]
        raw_p = self.out / "仓" / "实测仓_生.json"
        tidy_p = self.out / "仓" / "实测仓_整.json"
        lib = VectorStore(raw_p, tidy_p, ngr, sem, specs=axes,
                          export_to=str(self.out / "仓" / "三引擎导出_建仓.json"))
        t0 = time.time()
        fed = 0
        for i, it in enumerate(items, 1):
            if not isinstance(it, dict):
                continue
            t = (it.get("text") or "").strip()
            if len(t) >= 12:
                lib.admit(t[:400], {"reality": it.get("reality", "发言"),
                                    "cov": it.get("cov", 0.5),
                                    "source": it.get("source", f"merge#{i}")})
                fed += 1
            if i % 400 == 0:
                self.log(f"[D] admit {i}/{len(items)} fed={fed} {time.time()-t0:.1f}s")
        pr = lib.promote_all()
        lib.save()
        build = round(time.time() - t0, 1)
        self.ledger["store"] = {"fed": fed, "promoted": pr.get("promoted"),
                                "held_raw": pr.get("held_raw"), "reasons": pr.get("拦由"),
                                "secs": build, "stats": lib.stats()}
        self.save()
        self.log(f"[D] 建仓：喂 {fed} → 升 {pr.get('promoted')} 拦 {pr.get('held_raw')}（{build}s）")
        return lib, axes, raw_p, tidy_p

    # ── E：N 轮睡眠重放 ────────────────────────────────────
    def stage_sleep(self, tidy_p):
        self.log(f"[E] sleep {self.a.rounds} 轮开始（真重放，可能较久；进度见本日志）…")
        r = self.cli(["sleep", "--store", str(tidy_p), "--rounds", str(self.a.rounds),
                      "--registry", str(REG)], timeout=max(1800, self.a.rounds * 3))
        self.ledger["sleep"] = {"exit": r["exit"], "secs": r["secs"], "rounds": self.a.rounds,
                                "first": r["first"], "last": r["last"],
                                "stdout_tail": r["out"][-3000:]}
        self.save()
        self.log(f"[E] sleep {self.a.rounds} 完成：exit={r['exit']} {r['secs']}s :: {r['first'][:180]}")

    # ── F：全功能检查（步骤与 2026-12-15 实测同口径） ──────
    def stage_functions(self, raw_p, tidy_p):
        store = str(tidy_p)
        t_f = time.time()
        self.q("F1 audit(真仓)", ["audit", "--store", store, "--registry", str(REG)])
        self.q("F2 view(真仓)", ["view", "--store", store, "--registry", str(REG)])
        self.q("F3 export(真仓)", ["export", "--store", store,
                                    "--out", str(self.out / "仓" / "导出_三引擎.json")])
        queries = self.a.consult_query or [
            "正交思维怎样保护已有代码不被新功能弄崩",
            "激活率和记忆压缩只留常驻集有什么不同",
            "zstd 多帧流复制该用哪种方式",
        ]
        for k, qtext in enumerate(queries, 1):
            self.q(f"F4.{k} consult", ["consult", qtext, "--store", store], timeout=180)
        self.q("F4.4 consult --judge", ["consult", "正交不等于自明", "--store", store, "--judge"],
               timeout=180)
        self.q("F4.5 consult --judge --dims auto",
               ["consult", "正交不等于自明", "--store", store, "--judge", "--dims", "auto"],
               timeout=180)

        org_files = sorted(p for p in self.org.glob("org_*.json") if "临时向量库" not in p.name)
        if org_files:
            first_org = str(org_files[0])
            self.q("F5.1 sentinel", ["sentinel", "--lib", first_org])
            self.q("F5.2 suspects collect", ["suspects", "--lib", first_org])
            self.q("F5.3 suspects show", ["suspects", "--show"])
        else:
            self.log("[F5] 无 organize 产物，跳过 sentinel/suspects")

        specs = [str(SAMPLE / n) for n in ("尺_负荷.json", "尺_情绪.json", "尺_速度.json")]
        corpus = str(SAMPLE / "语料.txt")
        if all(Path(s).is_file() for s in specs) and Path(corpus).is_file():
            self.q("F6.1 read", ["read", "--spec", specs[0], "--text", "夜班整理要省算力"])
            self.q("F6.2 rooms", ["rooms", "--spec", specs[0], "--file", corpus])
            self.q("F6.3 lookup", ["lookup", "--spec", specs[0], "--level", "3", "--corpus", corpus])
            self.q("F6.4 activity", ["activity", "--spec", specs[0], "--spec", specs[1],
                                     "--spec", specs[2], "--file", corpus])
            self.q("F6.5 house", ["house", "--spec", specs[0], "--spec", specs[1],
                                  "--spec", specs[2], "--file", corpus])
            self.q("F6.6 accept", ["accept", "--spec", specs[2], "--others", specs[0],
                                   "--others", specs[1]])
            tmp = self.out / "尺_速度_tmp.json"
            shutil.copy2(specs[2], tmp)
            self.q("F6.7 freeze(临时)", ["freeze", "--spec", str(tmp), "--origin", "--fingerprint"])
        else:
            self.log("[F6] 样本/尺系样本 缺失，跳过样本尺系检查")

        self.q("F7.1 registry", ["registry", "--registry", str(REG)])
        self.q("F7.2 registry --call", ["registry", "--registry", str(REG), "--call", "确定性尺"])
        self.q("F7.3 route", ["route", "--registry", str(REG), "--text", "整理成熟度落在哪"],
               note="已知缺陷：定稿注册表 origin 128d 与 sem 28d 跨宇宙，可能 ValueError")
        self.q("F7.4 langcheck", ["langcheck", "--spec", specs[0], "--text", "负重极轻"])
        self.q("F7.5 sweep", ["sweep", "--registry", str(REG)])
        self.q("F7.6 changelog recent", ["changelog", "--recent", "5"])
        self.q("F7.7 concepts list", ["concepts", "--list"])
        self.q("F8.1 nerve fire(未登记)", ["nerve", "direction_done", "--direction", "不存在方向"])
        self.q("F8.2 nerve history", ["nerve", "--history"])

        layer = self.a.cards_layer
        if layer and Path(layer).is_file():
            self.q("F8.3 cards(dry-run)", ["cards", "要合入代码了怎么验", "--layer", str(layer)])
        else:
            shell = self.out / "牌层壳.json"
            if not shell.exists():
                shell.write_text(json.dumps({
                    "schema": "hipposcript-fullcycle/1.0", "coord_engine": "none",
                    "vec_engine": "none",
                    "cards": {"T01": {"牌": "合入前先跑回归", "reality": "待应用"}}},
                    ensure_ascii=False, indent=1), encoding="utf-8")
            self.q("F8.3 cards(dry-run)", ["cards", "要合入代码了怎么验", "--layer", str(shell)],
                   note="用空壳牌层（无锚向量 → 候选可为空）；测真牌层请传 --cards-layer")

        # python -m hippo1.structure_enzyme 不经 cli，单独起子进程
        _t0 = time.time()
        _r = subprocess.run([PY, "-m", "hippo1.structure_enzyme", "--text",
                             "（重点）这是普通说明。\n端口: 3090 已改完。"],
                            capture_output=True, text=True, encoding="utf-8", errors="replace",
                            env=self.env, cwd=str(PKG))
        o = (_r.stdout or "").strip().splitlines() or (_r.stderr or "").strip().splitlines() or [""]
        self.rec("F9 structure_enzyme", {"exit": _r.returncode,
                                         "secs": round(time.time() - _t0, 2),
                                         "first": o[0][:200], "last": o[-1][:240]})

        # F10/F11：ask/selftest 属上一代发布入口 dsh-hippo1/hippo.py（同级目录）；有则跑，无则跳过
        old = PKG.parent / "dsh-hippo1" / "hippo.py"
        if old.is_file():
            self.q("F10 ask(上一代发布入口)", ["ask", "启动链条必须确定性单向加载"], exe=old)
            self.q("F11 selftest(上一代发布入口)", ["selftest"], exe=old, timeout=600)
        else:
            self.log("[F10/F11] 同级 dsh-hippo1/hippo.py 不在，跳过 ask/selftest（本包入口是 python -m hippo1.cli + setup.py）")
        self.ledger["functions_secs"] = round(time.time() - t_f, 1)
        self.save()

    # ── G：抽样看向量（不出门看全文） ──────────────────────
    def stage_sample(self, lib, axes, tidy_p):
        try:
            td = json.loads(tidy_p.read_text(encoding="utf-8"))
            titems = td.get("items", {})
            keys = list(titems.keys())
            rnd = random.Random(self.a.seed)
            sample = rnd.sample(keys, min(30, len(keys)))
            axis_ids = {a.id for a in axes}
            bad, vec_dims, mismatch = [], {}, 0
            for tx in sample:
                it = titems[tx]
                co = it.get("coords") or {}
                if not co:
                    bad.append({"why": "empty_coords"})
                for sid, val in co.items():
                    if sid not in axis_ids:
                        bad.append({"why": "unknown_axis", "axis": sid})
                    dist = val[1] if isinstance(val, (list, tuple)) and len(val) > 1 else None
                    if not isinstance(dist, (int, float)) or dist > 0.722 or dist < 0:
                        bad.append({"why": "dist_out_of_range", "axis": sid})
                for vk in ("vec", "vec_sem", "vec_ngram", "vec_sem28"):
                    if vk in it and isinstance(it[vk], list):
                        vec_dims[vk] = vec_dims.get(vk, set()) | {len(it[vk])}
                        if any((not isinstance(x, (int, float)) or x != x or abs(x) > 1e6)
                               for x in it[vk]):
                            bad.append({"why": "vector_nonfinite", "key": vk})
                try:
                    if lib.coords(tx) != co:
                        mismatch += 1
                        bad.append({"why": "coords_recompute_mismatch"})
                except Exception as e:  # noqa: BLE001
                    bad.append({"why": "coords_recompute_error", "err": str(e)[:80]})
            self.ledger["vector_sample"] = {
                "n_items": len(keys), "n_sample": len(sample), "seed": self.a.seed,
                "bad_count": len(bad), "bad": bad[:20], "coords_mismatch": mismatch,
                "vec_dims": {k: sorted(v) for k, v in vec_dims.items()}}
            self.save()
            self.log(f"[G] 抽样 {len(sample)}/{len(keys)} 条：bad={len(bad)} coords_mismatch={mismatch} vec_dims={self.ledger['vector_sample']['vec_dims']}")
        except Exception as e:  # noqa: BLE001
            self.ledger["vector_sample"] = {"error": str(e)[:200]}
            self.save()
            self.log("[G] 抽样异常：" + str(e)[:200])


def main():
    ap = argparse.ArgumentParser(description="海马体插件全量功能实测参照脚本")
    ap.add_argument("--sessions", required=True, help="会话来源目录（递归找 *.jsonl.zstd）")
    ap.add_argument("--out", required=True, help="唯一写入目录（必须在包外）")
    ap.add_argument("--rounds", type=int, default=1000)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--pattern", default="*.jsonl.zstd")
    ap.add_argument("--seed", type=int, default=20261215)
    ap.add_argument("--cards-layer", default="")
    ap.add_argument("--consult-query", action="append", default=[])
    a = ap.parse_args()

    out = Path(a.out).resolve()
    try:
        out.relative_to(PKG)
        raise SystemExit("[拒绝] --out 不能位于插件包内（防污染发布件）。请给包外独立目录。")
    except ValueError:
        pass
    if not Path(a.sessions).is_dir():
        raise SystemExit(f"[拒绝] --sessions 不是目录：{a.sessions}")
    if not REG.is_file():
        raise SystemExit(f"[拒绝] 找不到定稿注册表：{REG}")
    for d in (out / "语料快照", out / "仓" / "整理产物", out / "账目"):
        d.mkdir(parents=True, exist_ok=True)

    r = Run(a)
    r.log(f"=== 全量功能实测开始（包根 {PKG.name}；rounds={a.rounds}；limit={a.limit}）===")
    snaps = r.stage_snapshot()
    if not snaps:
        raise SystemExit("[拒绝] 没找到任何匹配的会话文件（检查 --sessions / --pattern）。")
    rows, cores, fails = r.stage_organize(snaps)
    items = r.stage_merge()
    lib, axes, raw_p, tidy_p = r.stage_store(items)
    r.stage_sleep(tidy_p)
    r.stage_functions(raw_p, tidy_p)
    r.stage_sample(lib, axes, tidy_p)

    r.ledger["finished"] = now()
    r.ledger["wall_secs"] = round(time.time() - r.t_wall, 1)
    r.save()
    steps = r.ledger["steps"]
    nz = [f"{s['step']}(exit {s['exit']})" for s in steps if s["exit"] != 0]
    print("\n══ 结果汇总 ══")
    print(f"墙钟 {r.ledger['wall_secs']}s（{r.ledger['started']} → {r.ledger['finished']}）")
    print(f"语料 {len(snaps)} 份｜organize 失败 {fails}｜rows {rows}｜cores {cores}｜merge {len(items)} 条")
    print(f"建仓：喂 {r.ledger['store']['fed']} → 升 {r.ledger['store']['promoted']} 拦 {r.ledger['store']['held_raw']} {r.ledger['store'].get('reasons')}")
    print(f"sleep {a.rounds} 轮 exit={r.ledger['sleep']['exit']} {r.ledger['sleep']['secs']}s：{r.ledger['sleep']['first']}")
    print(f"功能检查 {len(steps)} 步：exit0 {sum(1 for s in steps if s['exit']==0)}｜非零 {len(nz)}：{'；'.join(nz) or '无'}")
    print(f"抽样：{r.ledger.get('vector_sample')}")
    print(f"账目：{r.ledger_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
