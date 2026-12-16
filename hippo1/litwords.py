# -*- coding: utf-8 -*-
"""litwords.py —— 词级多维文学尺读词器（内核版；随包预置词库，零外部依赖）。

用法（包根目录；`python -m hippo1.cli litwords ...` 是同一实现）：
    python -m hippo1.litwords --list
    python -m hippo1.litwords --word "月光"
    python -m hippo1.litwords --text "月光落在旧怀表上，父亲沉默了很久。" [--json]
    python -m hippo1.litwords --file 小说稿.txt [--json]
    python -m hippo1.litwords --self-check
    python 场景资产/文学/词级/lit_word_rulers.py ...   # 场景薄壳入口，同实现

它做什么：
  · 读 `词级文学库.json`（预置词→多维度标注：6 个梯度维 + 意象域 + 感官通道 + 话语功能）；
  · 读 `词级文学尺表.json`（9 把已冻结的词级文学专用尺，scene=文学，id=LIT-W-01..09）；
  · 按最长匹配把文本切成词；每个词逐尺调用 hippo1 原生 read()：
      已知词 → 得到该尺的房间号 level、档位标签、cos / sin 距离；
      未收录词或不适用该维 → level=None 并如实说明原因（不硬猜、不硬塞）。
  · 输出单词语读 & 整段聚合：覆盖率、未知词、各尺分布/均值、主要意象域/感官通道/功能。

坐标系边界（重要）：
  · 这些是**词级文学专用尺组**（domain / temporary / scene=文学），随包预置开箱可用，
    不占 06_通用尺 的 18 根冻结通用轴，也不改原有 10 把句子级文学通用尺 `文学尺表.json`。
  · 每把词级尺有自己的词级编码器（fp 含尺 id + 词库指纹），原型向量在二维弧上等角排开；
    它把词库的元数据标注变成可复算的矢量读数，是"词典型定标"，不是大模型 embedding。
    因此**不能**与 18 轴 / 句子文学尺 / qwen 词尺的向量混算或直接比坐标。
  · 未收录词保持未收录：不拿单字特征硬凑一个文学档位；需要覆盖更多词，往 `词级文学库.json`
    的 words 里补标注，或用 `_build_word_assets.py` 重新生成（重建后指纹/尺表同步更新）。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from hippo1.gate import accept  # noqa: E402
from hippo1.read import read  # noqa: E402
from hippo1.spec import RulerSpec  # noqa: E402


def _find_asset_dir() -> Path:
    """定位词级资产目录：发布包 <pkg>/场景资产/文学/词级 或开发树
    <根>/10_聚合发布/佳佳的海马体插件/场景资产/文学/词级；可用 HIPPO_LIT_ASSETS 覆盖。"""
    here = Path(__file__).resolve()
    cands = []
    env = os.environ.get("HIPPO_LIT_ASSETS", "")
    if env:
        cands.append(Path(env))
    if len(here.parents) >= 2:
        cands.append(here.parents[1] / "场景资产" / "文学" / "词级")
    if len(here.parents) >= 3:
        cands.append(here.parents[2] / "10_聚合发布" / "佳佳的海马体插件"
                     / "场景资产" / "文学" / "词级")
    for c in cands:
        if (c / "词级文学库.json").is_file() and (c / "词级文学尺表.json").is_file():
            return c
    raise FileNotFoundError(
        "找不到词级文学资产（词级文学库.json/词级文学尺表.json）；"
        "请在插件包或开发树中运行，或设 HIPPO_LIT_ASSETS 指向资产目录")


ASSET_DIR = _find_asset_dir()
WORD_LIB_PATH = ASSET_DIR / "词级文学库.json"
RULER_PATH = ASSET_DIR / "词级文学尺表.json"
RULER_FIELDS = {
    "LIT-W-01": "具身感官度",
    "LIT-W-02": "情绪效价",
    "LIT-W-03": "情绪强度",
    "LIT-W-04": "语体雅俗",
    "LIT-W-05": "抽象层级",
    "LIT-W-06": "动势力度",
    "LIT-W-07": "意象域",
    "LIT-W-08": "感官通道",
    "LIT-W-09": "话语功能",
}


class LitWordEncoder:
    """词典型的词级尺编码器：每个标注档位对应一段弧上的一个单位原型向量。

    · 已知词（该尺有标注）→ 其档位的原型向量（cos=1，sin 距离=0 到本档锚）；
    · 不适用/未标注词 → 零向量，coverage=0 → read() 如实报 low-coverage（level=None）；
    · fp 由尺 id+档数+词库指纹决定：换词库标注＝换这个尺的宇宙，旧读数不混用。
    纯标准库、完全确定，不联网不依赖 embedding 服务。
    """

    name = "lit-word"
    dim = 2

    def __init__(self, ruler_id: str, n_levels: int, word_to_level: dict, lex_fp: str):
        self.ruler_id = ruler_id
        self.n = int(n_levels)
        if self.n < 2:
            raise ValueError("词级尺至少 2 档")
        self.map = {str(w): int(l) for w, l in word_to_level.items()
                    if l is not None and 1 <= int(l) <= self.n}
        self.fp = f"litword-{ruler_id.lower()}-n{self.n}-{lex_fp}"
        self.name = f"lit-word:{ruler_id}"
        self._proto = {}
        step = 18.0  # 相邻档 18°：相邻 cos≈0.951 <0.995，隔档 cos≈0.809 < 相邻，A2/A3 可过
        for i in range(self.n):
            ang = math.radians((i - (self.n - 1) / 2.0) * step)
            self._proto[i + 1] = [round(math.cos(ang), 12), round(math.sin(ang), 12)]

    def encode(self, text: str):
        lvl = self.map.get(text)
        if lvl is None:
            return [0.0, 0.0]
        return list(self._proto[lvl])

    def coverage(self, text: str) -> float:
        return 1.0 if text in self.map else 0.0


def _read_json(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def load_assets(word_path: Path | str | None = None,
                ruler_path: Path | str | None = None):
    """读取预置词库＋尺表，返回 (library, ruler_entries, lex_fp, specs, encoders)。"""
    wp = Path(word_path) if word_path else WORD_LIB_PATH
    rp = Path(ruler_path) if ruler_path else RULER_PATH
    lib = _read_json(wp)
    rt = _read_json(rp)
    # 跨平台稳定：CRLF/LF 检查后行尾不同不应改词库宇宙指纹（git .gitattributes eol=lf 实测踩坑）
    lex_fp = hashlib.md5(wp.read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:8]
    words = lib["words"]
    entries = []
    specs = {}
    encoders = {}
    for raw in rt["rulers"]:
        sp = RulerSpec.from_json(raw)
        specs[sp.id] = sp
        field = RULER_FIELDS.get(sp.id) or raw.get("dimension")
        labels = raw.get("level_labels") or {}
        rev = {str(v): int(k) for k, v in labels.items()}
        w2l = {}
        for w, rec in words.items():
            val = rec.get(field)
            if val is None or val == "":
                continue
            if isinstance(val, int):
                lvl = val
            else:
                lvl = rev.get(str(val))
            if lvl is not None:
                w2l[w] = lvl
        enc = LitWordEncoder(sp.id, len(sp.levels()), w2l, lex_fp)
        encoders[sp.id] = enc
        merged = dict(raw)
        merged["dimension"] = field
        merged["level_labels"] = labels
        entries.append(merged)
    return lib, entries, lex_fp, specs, encoders


def _ruler_meta(entries):
    return {e["id"]: {"name": e.get("name", e["id"]),
                      "dimension": e.get("dimension", e["id"]),
                      "measures": e.get("measures", ""),
                      "level_labels": e.get("level_labels", {}),
                      "kind": e.get("kind", "degree")} for e in entries}


def read_word_all(word: str, specs: dict, encoders: dict, meta: dict, known: bool = True):
    """一个词在全部词级尺上的读数：{ rids: {level,label,pos,cos,distance,reason}, ... }"""
    out = {}
    for rid in sorted(specs):
        sp = specs[rid]
        enc = encoders[rid]
        m = meta[rid]
        r = read(word, sp, enc)
        lvl = r["level"]
        out[rid] = {
            "dimension": m["dimension"],
            "level": lvl,
            "label": m["level_labels"].get(str(lvl)) if lvl is not None else None,
            "pos": r.get("pos"),
            "cos": r.get("cos"),
            "distance": r.get("distance"),
            "reason": None if lvl is not None else (r.get("reasons") or {}).get("level"),
        }
    return out


_TOKEN_RUN = re.compile(r"[\u3400-\u9fffA-Za-z0-9]+")


def tokenize(text: str, vocab: set[str]):
    """最长匹配分词（只切中文/字母数字；标点与空白跳过但记录 offset）。"""
    maxlen = max((len(w) for w in vocab), default=1)
    out = []
    for m in _TOKEN_RUN.finditer(text or ""):
        seg = m.group(0)
        i = 0
        while i < len(seg):
            ch = seg[i]
            if "\u3400" <= ch <= "\u9fff":
                hit = None
                for L in range(min(maxlen, len(seg) - i), 0, -1):
                    cand = seg[i:i + L]
                    if cand in vocab:
                        hit = cand
                        break
                if hit is None:
                    hit = ch
                out.append({"w": hit, "start": m.start() + i, "known": hit in vocab})
                i += len(hit)
            else:
                j = i
                while j < len(seg) and not ("\u3400" <= seg[j] <= "\u9fff"):
                    j += 1
                w = seg[i:j]
                out.append({"w": w, "start": m.start() + i, "known": False})
                i = j
    return out


def analyze_text(text: str, lib: dict, specs: dict, encoders: dict, meta: dict,
                 rows_out: bool = True):
    words = lib["words"]
    toks = tokenize(text, set(words))
    dim_summary = {rid: {"dimension": meta[rid]["dimension"], "kind": meta[rid]["kind"],
                         "n_applicable": 0, "sum": 0.0, "values": [],
                         "dist": Counter()} for rid in sorted(specs)}
    tokens = []
    unknown = Counter()
    for idx, t in enumerate(toks):
        w = t["w"]
        known = t["known"]
        rec = words.get(w) if known else None
        if not known:
            unknown[w] += 1
        row = {"i": idx, "w": w, "start": t["start"], "known": bool(known)}
        if known:
            rr = read_word_all(w, specs, encoders, meta, known=True)
            # 只保留该词被标注的尺（value 存在）的读数；不适用维仍保留 reason for transparency
            row["readings"] = rr
            for rid, r in rr.items():
                if r["level"] is not None:
                    dsum = dim_summary[rid]
                    dsum["n_applicable"] += 1
                    dsum["values"].append(r["level"] if meta[rid]["kind"] == "degree" else None)
                    lbl = r["label"] if r["label"] is not None else str(r["level"])
                    dsum["dist"][lbl] += 1
                    if meta[rid]["kind"] == "degree":
                        dsum["sum"] += r["level"]
        tokens.append(row)
    summary = {}
    for rid, d in dim_summary.items():
        kind = meta[rid]["kind"]
        s = {"dimension": d["dimension"], "kind": kind,
             "n_applicable": d["n_applicable"],
             "dist": dict(d["dist"].most_common())}
        if kind == "degree" and d["n_applicable"]:
            s["mean_level"] = round(d["sum"] / d["n_applicable"], 2)
        summary[rid] = s
    n = len(toks)
    known_n = sum(1 for t in toks if t["known"])
    res = {
        "text_chars": len(text or ""),
        "tokens": n,
        "known_tokens": known_n,
        "coverage": round(known_n / n, 3) if n else 0.0,
        "unknown": dict(unknown.most_common(30)),
        "summary": summary,
    }
    if rows_out:
        res["rows"] = tokens
    return res


def _fmt_word(word: str, rr: dict, meta: dict):
    parts = []
    for rid in sorted(rr):
        r = rr[rid]
        if r["level"] is None:
            continue
        parts.append(f"{r['dimension']}={r['label']}(L{r['level']})")
    return f"{word}: " + ("｜".join(parts) if parts else "（词库无适用标注）")


def self_check(verbose: bool = True) -> int:
    lib, entries, lex_fp, specs, encoders = load_assets()
    meta = _ruler_meta(entries)
    words = lib["words"]
    problems = []
    # 1) 词库字段合法性：每个词只许出现已知维度字段；未知取值拒绝
    allowed_fields = set(RULER_FIELDS.values())
    for w, rec in words.items():
        extra = set(rec) - allowed_fields
        if extra:
            problems.append(f"{w}: 未知字段 {sorted(extra)}")
        for rid, field in RULER_FIELDS.items():
            val = rec.get(field)
            if val is None or val == "":
                continue
            labels = meta[rid]["level_labels"]
            if isinstance(val, int):
                if str(val) not in labels:
                    problems.append(f"{w}: {field} 档位 {val} 不在 1..{len(labels)}")
            elif str(val) not in set(labels.values()):
                problems.append(f"{w}: {field} 标签「{val}」不在尺表")
    # 2) 每把尺：冻结指纹/自指/成梯复测
    for rid in sorted(specs):
        sp = specs[rid]
        enc = encoders[rid]
        g = accept(sp, enc, others=[], axes=[])
        if not g["ok"]:
            bad = {k: v for k, v in g["checks"].items() if not v["pass"]}
            problems.append(f"{rid}: accept 未过: {bad}")
        if sp.encoder_fp != enc.fp:
            problems.append(f"{rid}: encoder_fp 不匹配（词库或编码器已变，需重建尺表）")
        if sp.anchor_fp != sp.fingerprint(enc):
            problems.append(f"{rid}: anchor_fp 不匹配（锚/词库已变，需重建尺表）")
        if verbose:
            print(f"{rid} {sp.name}: accept={'✓' if g['ok'] else '✗'} usable={g['usable']} "
                  f"anchors={[sp.anchors[l] for l in sp.levels()]}")
    # 3) 词→读回：抽样检查每个词每个标注维都读回同档
    mismatches = 0
    for w, rec in words.items():
        rr = read_word_all(w, specs, encoders, meta)
        for rid, field in RULER_FIELDS.items():
            val = rec.get(field)
            if val is None or val == "":
                continue
            want = val if isinstance(val, int) else None
            if want is not None and rr[rid]["level"] != want:
                mismatches += 1
                problems.append(f"{w}: {rid} 标注={val} 读回={rr[rid]['level']}")
    # 4) 演示句
    demo = "月光落在旧怀表上，父亲沉默了很久。"
    r = analyze_text(demo, lib, specs, encoders, meta)
    if verbose:
        print(f"词库 {len(words)} 词 · 尺 {len(specs)} 把 · 词库指纹 {lex_fp}")
        print(f"演示句「{demo}」→ {r['known_tokens']}/{r['tokens']} 词已收录（{r['coverage']*100:.0f}%）")
        print("未知词:", "、".join(r["unknown"]) or "（无）")
    if mismatches or problems:
        print("SELF-CHECK ✗", file=sys.stderr)
        for p in problems[:30]:
            print("  -", p, file=sys.stderr)
        return 1
    if verbose:
        print("SELF-CHECK ✓ 词库合法 · 9 把词级尺全部冻结指纹复测通过 · 全词读回自洽")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="海马体·词级多维文学尺读词器（随包预置词库）")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--list", action="store_true", help="列出词库里的词与尺")
    g.add_argument("--word", help="读一个词在全部词级文学尺上的档位")
    g.add_argument("--text", help="读一段文字（逐词 + 维度聚合）")
    g.add_argument("--file", help="读一个 UTF-8 文本文件")
    g.add_argument("--self-check", action="store_true", help="复测词库/尺表/冻结指纹/读回")
    ap.add_argument("--json", action="store_true", help="输出完整 JSON 证据")
    ap.add_argument("--no-rows", action="store_true", help="文本分析不输出逐词明细（仅聚合）")
    a = ap.parse_args(argv)
    if a.self_check:
        return self_check()
    lib, entries, lex_fp, specs, encoders = load_assets()
    meta = _ruler_meta(entries)
    words = lib["words"]
    if a.list:
        if a.json:
            print(json.dumps({"words": len(words), "rulers": meta,
                              "vocab": sorted(words)}, ensure_ascii=False, indent=1))
            return 0
        print(f"词级文学库：{len(words)} 词 · 词库指纹 {lex_fp}")
        print(f"词级文学尺：{len(specs)} 把（scene=文学 · role=domain · grade=temporary）")
        for rid in sorted(meta):
            m = meta[rid]
            labels = " / ".join(f"{k}={v}" for k, v in sorted(m["level_labels"].items(), key=lambda x: int(x[0])))
            print(f"  {rid} {m['dimension']}（{m['kind']}）: {labels}")
        print("词库预览:", "、".join(sorted(words)[:60]), "…")
        return 0
    if a.word:
        w = a.word.strip()
        known = w in words
        rr = read_word_all(w, specs, encoders, meta)
        if a.json:
            print(json.dumps({"word": w, "known": known, "readings": rr}, ensure_ascii=False, indent=1))
            return 0 if known else 1
        if not known:
            print(f"「{w}」未收录在词级文学库（保持未知，不硬塞档位）。")
            return 1
        print(_fmt_word(w, rr, meta))
        return 0
    text = a.text if a.text is not None else (Path(a.file).read_text(encoding="utf-8") if a.file else None)
    if text is None:
        ap.print_help()
        return 2
    res = analyze_text(text, lib, specs, encoders, meta, rows_out=not a.no_rows)
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return 0
    print(f"文本 {res['text_chars']} 字符 · 切出 {res['tokens']} 词 · 已收录 {res['known_tokens']} 词（{res['coverage']*100:.0f}%）")
    if res.get("unknown"):
        print("未收录词（不硬猜）:", "、".join(res["unknown"]))
    if res.get("rows"):
        print("\n逐词读数:")
        for t in res["rows"]:
            if not t["known"]:
                print(f"  [{t['i']:>2}] {t['w']}  —— 未收录")
            else:
                rr = t["readings"]
                parts = [f"{rr[r]['dimension']}={rr[r]['label']}" for r in sorted(rr) if rr[r]["level"] is not None]
                print(f"  [{t['i']:>2}] {t['w']}  " + "｜".join(parts))
    print("\n维度聚合（只统计该维适用的已收录词）:")
    for rid in sorted(res["summary"]):
        s = res["summary"][rid]
        if s["n_applicable"] == 0:
            continue
        extra = f" · 均值 {s['mean_level']}" if "mean_level" in s else ""
        print(f"  {rid} {s['dimension']}：n={s['n_applicable']}{extra} · 分布 {s['dist']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
