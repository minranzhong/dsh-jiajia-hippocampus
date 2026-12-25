r"""vector_store.py —— 第二十一层·向量存储管理库（项目约定：容器守，不参数守）

设计原文：「再一层向量存储管理库保证每层的杂质或者污染不会进入整理向量库层，
进入代二次处理向量库层。整理好的进入整理向量库层。」

三仓两闸的正交设计：
  生仓（代二次处理）：admit 唯一落点，全收（脏数据也留证据）；
  整理仓：无直接写入口——只有 promote_gate 过闸才进，物理上杂质到不了；
  故事仓（预留）：虚构/设定现实层的家，不混记忆账（G4 已拦，仓未开）。
升格闸五条（锚体系 A 闸同族，补"记忆向量无闸"的缺口）：
  G1 落位：land 非空；G2 覆盖：cov ≥ sem.MIN_COVERAGE；
  G3 未确认：unconfirmed 一律留在生仓等慢路复核；
  G4 现实：虚构/设定不入记忆整理仓；
  G5 正交：与整理仓 cos≥0.98 不重复升格（重复也是污染，count 归并）。
search 主路默认只查整理仓——隔离靠容器不靠参数，忘传参不存在漏。
"""
from __future__ import annotations

import re
import unicodedata
from typing import List, Optional

from .encoder import cosine
from .vectorlib import MemoryVectorLib

DUP_COS = 0.98          # G5：整理仓防重复阈（与 suspects 宽容带不同目的）
OK_REALITY = ("已应用", "发言", "陈述", "假设")
# 变体防线（探针实证 2026-12-10）：现实里有空串/零宽/BOM/代理对残片
# /RTL 反转符这些怪东西——入口先消毒，G0 再判实质，闸不信外部 meta 独裁
_INVISIBLE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060\ufeff]")
_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")
_LONE_SURR = re.compile(r"[\ud800-\udfff]")
# G6 模态闸（多模态探针＋逐条归因 2026-12-10）：只拦真非语言载荷——
# 浮点 dump（行首或内嵌、空格散列也算）、base64/data-uri 大块（混合消息
# 里嵌一段也算）、embedding/latent dump。whisper 转写/占位行是合法文字，
# 不误伤。被拦者留生仓＝多模态原料候处，将来接真向量仓再处理。
_FLOAT_VEC = re.compile(
    r"^\s*\[?\s*-?\d+\.\d+\s*(?:[,\s]\s*-?\d+\.\d+\s*){8,}")
_FLOAT_EMBED = re.compile(r"\d+\.\d+(?:[,\s]+\d+\.\d+){15,}")
_B64_BLOB = re.compile(r"(?:data:(?:image|audio|video)/[a-z0-9+.-]+;base64,|"
                       r"base64,)["
                       r"A-Za-z0-9+/]{120,}={0,2}|[A-Za-z0-9+/]{240,}={2}")
_EMBED_DUMP = re.compile(r'"(?:embedding|latent)"\s*:\s*\['
                         r"|array\(\[.*dtype=(?:float|int)\d*\]", re.S)


def sanitize(text: str) -> str:
    """入口消毒：孤立代理对→U+FFFD（否则 utf-8 落盘炸），其余保留原样。
    只修"会毒害存储的"，不做内容改写——原形留着才是证据。"""
    return _LONE_SURR.sub("\ufffd", text)


def substance(text: str) -> str:
    """G0 用：去不可见/控制符＋NFKC 归一后的实质内容。"""
    t = _INVISIBLE.sub("", _CTRL.sub("", text))
    return unicodedata.normalize("NFKC", t).strip()


def digit_fp(text: str):
    """数字指纹：NFKC 归一后提数字序列。3090 vs 9090 指纹不同＝不同事实，
    cos 再高也不许 G5 合并（探针实证误案：端口号被当重复吞掉）。"""
    return tuple(re.findall(r"\d+", substance(text)))


def audit_items(items: dict, axis_ids, radius: float = 0.722) -> dict:
    """仓宪法循环检查（项目约定（12-10）入核，每轮必查）——四义务纯函数，
    只读数据不改判（报而不裁，与 sentinel 同族纪律）：
      C1 绝对坐标：coords 非空且全是注册的通用轴；距离数值且 ≤radius
      C2 指针来源：source 存在（档案@turn，encode 单向全靠它）
      C3 结构联系：共轴共档邻居或同 source 兄弟至少一条边
      C4 浮房诚实：ruler 非空不在轴册且未标 ruler_unanchored＝隐瞒
    返回 {"n", "violations"(前20条点名), "n_viol"}。"""
    axis_idx, src_idx = {}, {}
    for t, it in items.items():
        for sid, (lvl, _d) in (it.get("coords") or {}).items():
            axis_idx.setdefault(f"{sid}:{lvl}", []).append(t)
        if it.get("source"):
            src_idx.setdefault(it["source"], []).append(t)
    viol = []
    for t, it in items.items():
        cs = it.get("coords") or {}
        why = []
        if not cs or not all(k in axis_ids for k in cs):
            why.append("C1无坐标")
        elif any(not isinstance(d, (int, float)) or d > radius
                 for _l, d in cs.values()):
            why.append("C1距离域外")
        if not it.get("source"):
            why.append("C2无来源")
        linked = (any(len(axis_idx.get(f"{k}:{v[0]}", [])) > 1
                      for k, v in cs.items())
                  or len(src_idx.get(it.get("source", ""), [])) > 1)
        if not linked:
            why.append("C3无联系")
        rid = (it.get("ruler") or "").strip()
        if rid and rid not in axis_ids and not it.get("ruler_unanchored"):
            why.append("C4浮房未标")
        if why:
            viol.append({"text": t[:48], "viol": why})
    return {"n": len(items), "n_viol": len(viol), "violations": viol[:20]}


class VectorStore:
    def __init__(self, raw_path, tidy_path, enc, sem, specs=None,
                 audit_every: int = 3, export_to: str = None):
        self.raw = MemoryVectorLib(raw_path, enc)
        self.tidy = MemoryVectorLib(tidy_path, enc)
        self.sem = sem
        self.enc = enc
        # 主动执行导出钩子（项目约定（12-11））：给了路径，sleep/promote 有
        # 升格就自动把完整三引擎向量库刷到该文件——执行即导出，不靠人记得
        self.export_to = export_to
        # 宪法检查节律（项目约定（12-10）：每轮全山复检＝不高效，前面层都有
        # 防御）：①每升格轮只**即查增量**（新正账条目，防闸漏网）；
        # ②每 audit_every 轮做一次**全量**（防尺系换向后存量漂移）；
        # ③无升格轮跳过。检查逻辑仍是每轮在岗，只是范围随风险分层。
        self.audit_every = max(1, int(audit_every))
        self._promote_rounds = 0
        # 仓宪法（作者 12-10 两次定纲，设计原点 12-07 第四段）：
        # ①寻址必须锚在**通用轴**上——coords 只记落上的轴，未出现的
        #   轴默认 0 不占位（稀疏才是空间真相，全列 18 行＝表格不是坐标）；
        # ②向量住进专用尺的房子时，**那把尺自己必须在通用维度有坐标**
        #   （"那是给尺子住的、给尺子意义的坐标"）——尺锚缺了，住进去的
        #   向量就是浮房户，报 ruler_unanchored 明账不拒收（报而不裁）。
        self.axes = [sp for sp in (specs or []) if sp.role == "axis"]
        self.all_specs = list(specs) if specs else []

    def coords(self, text: str) -> dict:
        """通用轴稀疏绝对坐标：{轴id: [档位, sin距离]}——只记落上的轴。"""
        from .read import read as _read
        out = {}
        for sp in self.axes:
            r = _read(text, sp, self.sem)
            if r["level"] is not None:
                out[sp.id] = [r["level"], r["distance"]]
        return out

    def ruler_anchor(self, ruler_id: str) -> Optional[dict]:
        """专用尺在通用轴上的意义坐标（尺子住的坐标）。无＝浮房。"""
        from .read import ruler_coord
        sp = next((s for s in self.all_specs if s.id == ruler_id), None)
        if sp is None:
            return None
        rc = ruler_coord(sp, self.axes, self.sem)
        anchored = {aid: v["centroid_level"] or v["anchor_hits"]
                    for aid, v in rc.items()
                    if v["in_system"]}
        return anchored or None

    def links(self, text: str) -> dict:
        """结构联系（本体义务之二，同源派生不存重边）：共轴共档的仓内
        邻条＋同 source 条目——v0.5 设计原点"绝对坐标＋连线结构"。"""
        mine = self.coords(text)
        neighbors, same_src = [], []
        src = None
        for lib in (self.raw, self.tidy):
            for t2, it in lib.data.items():
                if t2 == text:
                    src = it.get("source")
                    continue
                shared = [f"{k}:{v[0]}" for k, v in mine.items()
                          if (it.get("coords") or {}).get(k, [None])[0]
                          == v[0]]
                if shared:
                    neighbors.append({"text": t2[:40], "shared": shared[:4]})
                if src and it.get("source") == src:
                    same_src.append(t2[:40])
        return {"neighbors": neighbors[:8], "same_source": same_src[:8]}

    def admit(self, text: str, meta: dict = None) -> dict:
        it = self.raw.admit(sanitize(text))
        it.update(meta or {})
        if self.axes and "coords" not in it:
            it["coords"] = self.coords(text)
            rid = (it.get("ruler") or "").strip()
            if rid and not self.ruler_anchor(rid):
                it["ruler_unanchored"] = True   # 浮房明账，不静默
        return it

    def admit_cores(self, cores: List[dict]) -> dict:
        """organize 产物批量入仓（主路接线点——治"仓悬空"）。"""
        for c in cores:
            self.admit(c["text"], {"level": c.get("land"),
                                   "ruler": (c.get("land") or "")[:2],
                                   "cov": c.get("cov", 0),
                                   "reality": c.get("reality", "发言"),
                                   "count": c.get("count", 1)})
        report = self.promote_all()
        self.save()
        return report

    # ── 升格闸 ──
    def gate(self, text: str, it: dict):
        """过闸判定：返回 (通过?, 拦由)。G0 自判内容实质，不信 meta。"""
        if len(substance(text)) < 2:
            return False, "G0无实质"
        if (_FLOAT_VEC.match(text) or _FLOAT_EMBED.search(text)
                or _B64_BLOB.search(text)
                or _EMBED_DUMP.search(text)):
            return False, "G6非语言模态"
        if it.get("level") is None and not self.axes:
            return False, "G1无落位"
        # G1 自判（63 重跑审计实证 2026-12-10）：有尺系的仓，落位以
        # **整条文本的现场坐标真值**为准——meta.level 是 organize 行级
        # 拼接标签（"T52"＝T5尺2档），行级≠块级，只当参考不当判据
        # （"闸不信外部 meta"原则的 G1 兑现）。
        if self.axes and not it.get("coords"):
            return False, "G1无绝对坐标"
        if float(it.get("cov", 0)) < getattr(self.sem, "MIN_COVERAGE", 0.3):
            return False, "G2低覆盖"
        if it.get("unconfirmed"):
            return False, "G3未确认"
        if it.get("reality", "发言") not in OK_REALITY:
            return False, "G4非现实"
        v = self.enc.encode(text)
        fp = digit_fp(text)
        sub_t = substance(text)
        for t2 in self.tidy.data:
            if digit_fp(t2) != fp:
                continue      # 硬特征不同＝不同事实，永不判重
            # 同指纹下两种重复形态（loop ③实证）：cos 近重叠，
            # 或实质内容互相包含（同记忆的不同截取＝也是重复）
            if (cosine(v, self.enc.encode(t2)) >= DUP_COS
                    or (len(sub_t) >= 8 and (
                        sub_t in substance(t2)
                        or substance(t2) in sub_t))):
                return False, "G5重复"
        return True, ""

    def promote_all(self) -> dict:
        """生仓全量过闸：合格者入整理仓并移出生仓（整理好的才进）。"""
        promoted, held = [], 0
        reasons = {}
        for text in list(self.raw.data):
            it = self.raw.data[text]
            ok, why = self.gate(text, it)
            if ok:
                t_it = self.tidy.admit(text, level=it.get("level"),
                                       ruler=it.get("ruler"))
                # 本体随行：坐标/来源/现实态一起进整理仓（仓宪法对
                # 两仓同权——正账丢了坐标等于白整理）
                t_it.update({k: it[k] for k in
                             ("coords", "source", "turn", "cov", "reality")
                             if k in it})
                del self.raw.data[text]
                promoted.append(text)
            else:
                reasons[why] = reasons.get(why, 0) + 1
                held += 1
        self._promote_rounds += 1
        rep = {"promoted": len(promoted), "held_raw": held,
                "拦由": reasons, "audit": self.audit_scope(promoted)}
        # 主动执行导出：本轮有进账且配了出口 → 完整向量库即时刷新
        if promoted and self.export_to:
            rep["exported"] = self.export_full(self.export_to)
        return rep

    def audit_scope(self, promoted: list) -> dict:
        """节律检查（1000 轮压测纠偏 2026-12-10）：全量巡检按**轮数**
        触发不按升格触发——长期无升格恰是换系漂移的高发窗口，绑升格
        会让哨兵在最该站岗的时候下岗。增量仍只在有进账时查。"""
        out = {}
        if promoted:
            out["scope"] = "increment"
            out["increment"] = self.audit(texts=promoted)
        if self._promote_rounds % self.audit_every == 0:
            out["full"] = self.audit()
            out["scope"] = (out.get("scope", "idle") + "+full")
        if not out:
            out = {"scope": "idle", "reason": "无进账且未到巡检轮"}
        return out

    def audit(self, texts: Optional[List[str]] = None) -> dict:
        """仓宪法体检（默认两仓全量；texts 给定则只查整理仓该子集——
        增量即查用）。报而不裁：违宪点名，不删不改。"""
        ax = {sp.id for sp in self.axes}
        if texts is not None:
            subset = {t: self.tidy.data[t] for t in texts
                      if t in self.tidy.data}
            return {"tidy": audit_items(subset, ax)}
        return {"tidy": audit_items(self.tidy.data, ax),
                "raw": audit_items(self.raw.data, ax)}

    def reorganize(self) -> dict:
        """代二次处理：规则/词表升级后生仓重过闸（候见室不是终点）。"""
        return self.promote_all()

    def sleep(self, rounds: int = 10) -> dict:
        """睡眠重放（作者 12-10 盖印："高频遍历才是海马体真正厉害"）：
        连跑 rounds 轮 reorganize——1000 轮压测实测 3.6s、状态同态收敛、
        节律巡检按轮自动触发。无缝衔接的常驻入口：新记忆入仓后
        随时 sleep，成本以毫秒计，serve 轮可挂定时。"""
        import time as _t
        t0 = _t.time()
        last, fulls = None, 0
        for _ in range(max(1, int(rounds))):
            last = self.reorganize()
            if "full" in (last.get("audit") or {}):
                fulls += 1
        return {"rounds": int(rounds), "seconds": round(_t.time() - t0, 3),
                "full_audits": fulls, "last": last, "stats": self.stats()}

    # ── 主路查询：只查整理仓（容器隔离，无参数可忘传）──
    def search(self, query: str, topk: int = 10):
        return self.tidy.search(query, topk=topk)

    def stats(self) -> dict:
        return {"生仓": len(self.raw.data), "整理仓": len(self.tidy.data)}

    def save(self):
        self.raw.save()
        self.tidy.save()

    # ── 第二十五层：主动执行结果导出完整向量库（项目约定（12-11））──
    def export_full(self, out_path, judge=None, judge_band=(0.25, 0.35)):
        """把整理仓导出为**三引擎完整向量库**：
        vec(ngram128) ＋ vec_sem(semtable28 本体，此前只留读数没存本体)
        ＋ coords/source/links ＋ judge_05b（0.5B 判定引擎参与：刀口带
        cov∈[0.25,0.35) 的条目逐条裁"有意义吗"，其余标 未裁）。
        judge=None 时不硬调（引擎缺席如实标注，不装成裁过）。"""
        import json as _json
        import os as _os
        import time as _t
        out = []
        n_judged = 0
        for text, it in self.tidy.data.items():
            cov = float(it.get("cov", 0))
            jd = None
            if judge is not None and judge_band[0] <= cov < judge_band[1]:
                try:
                    # 校准体 prompt（judge_calibrate 同款纪律：限定单字
                    # ＋二选一，"有意义吗"开放式会被续写污染——实测出过
                    # "**"/"删除" 等野答）
                    jd = judge("这段文字是有意义的记忆内容吗？"
                               "只回答一个字。\n文字：" + text[:100] +
                               "\n回答（是/否）：").strip()[:2]
                    n_judged += 1
                except Exception:
                    jd = "裁败"
            out.append({
                "text": text,
                "vec": it.get("vec"),                       # ngram128
                "vec_sem": self.sem.encode(text),           # semtable28 本体
                "coords": it.get("coords") or {},
                "source": it.get("source", ""),
                "turn": it.get("turn"), "reality": it.get("reality"),
                "cov": cov, "count": it.get("count", 1),
                "judge_05b": jd if jd else ("未裁(引擎缺)" if judge is None
                                            else "未裁(非刀口)"),
            })
        doc = {"schema": "hippo1-fullvec-v1",
               "engines": {"ngram": self.enc.fp, "sem": self.sem.fp,
                           "judge": "0.5b" if judge else None},
               "exported": _t.strftime("%F %T"),
               "n": len(out), "n_judged": n_judged, "entries": out}
        p = str(out_path)
        with open(p + ".tmp", "w", encoding="utf-8") as f:
            _json.dump(doc, f, ensure_ascii=False)
        _os.replace(p + ".tmp", p)          # 原子写
        return {"out": p, "n": len(out), "n_judged": n_judged}
