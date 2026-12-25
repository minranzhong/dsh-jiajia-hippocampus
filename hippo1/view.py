r"""view.py —— 活仓实时视图（第二十三层呈现件，项目约定（12-10）：
仪表盘必须随海马体整理变更而更新，不再是 12-09 的快照尸体）

一个函数一条命令：`hippo.py view --store 仓/xxx.json` 读**当下**仓文件
＋注册表轴集，跑 audit_items 宪法体检，渲染自包含 html（零服务）。
仓每整理一轮，重跑即刷新——视图永远是仓的投影。
"""
from __future__ import annotations

import html as _h
import json
import re
import time
from pathlib import Path
from typing import Optional, Sequence

from .vector_store import audit_items

_STYLE = ("body{font:14px/1.6 'Segoe UI',sans-serif;background:#12161c;"
          "color:#d8dee8;max-width:1080px;margin:auto;padding:16px}"
          "h3{color:#8fd0a8;margin:18px 0 6px}"
          ".card{background:#1a2028;border:1px solid #2a3440;"
          "border-radius:8px;padding:8px 12px;margin:6px 0}"
          ".meta{color:#7a8698;font-size:12px;margin-top:4px}"
          ".bad{color:#ff8f8f;font-weight:bold}.un{color:#e8c06a}"
          "#top{background:#1a2028;padding:10px 14px;border-radius:8px}"
          "a{color:#7ab8e8;text-decoration:none}")


def store_html(store_path, out_path=None, axis_ids: Sequence[str] = (),
               title: Optional[str] = None) -> dict:
    """渲染仓 json 为**页面组**：总览＋每会话下钻页（同目录相对链接，
    整组搬家不断链——作者 12-10 实证病根：单页迁移把 href 扯断＋状态烤死）。
    状态永远从当下仓 json 现读——仓变了重跑即最新。
    v3（作者追问"65% 却没查看按钮，我没看到我说过的"）：
    ①自动配对生仓 → **未落位候处区**整段列出（红灯必须照出灯下是谁）；
    ②仓侧跑 sentinel 断言 → **报警样本清单**逐条锚点直达；
    ③条目卡带 id 锚，报警可点跳。"""
    p = Path(str(store_path))
    d = json.loads(p.read_text(encoding="utf-8"))
    items = d["items"] if isinstance(d, dict) and "items" in d else d

    # ① 配对生仓（xxx_整.json ↔ xxx_生.json）——说过的没进正账的都在那
    raw_items: dict = {}
    mate = p.with_name(p.name.replace("_整", "_生"))
    if mate != p and mate.is_file():
        rd = json.loads(mate.read_text(encoding="utf-8"))
        raw_items = rd["items"] if isinstance(rd, dict) and "items" in rd else rd

    ax = set(axis_ids)
    rep = audit_items(items, ax) if ax else {"n": len(items),
                                             "n_viol": -1,
                                             "violations": []}
    # ② 哨兵仓侧断言（rows 缺席：C1/C4/C5/C6 照跑，C2/C3/C7 自然空）
    sent = []
    try:
        from .sentinel import check as _sent
        from .semtable import BuiltinSemEncoder as _S
        cores = [{"rid": i, "text": t} for i, t in enumerate(items)]
        sent = _sent([], cores, sem=_S())
    except Exception:
        pass    # 哨兵缺席不毁视图（报而不裁也不报假故障）
    rid2text = {i: t for i, t in enumerate(items)}
    # 聚类：首个命中轴:档 为簇键（无落位单列）
    clusters: dict = {}
    sessions: dict = {}
    text2rid = {t: i for i, t in enumerate(items)}
    for t, it in items.items():
        cs = it.get("coords") or {}
        key = next((f"{k}:{v[0]}" for k, v in sorted(cs.items())), "未落位")
        clusters.setdefault(key, []).append((t, it))
        sid = (it.get("source") or "?").split("@")[0]
        sessions.setdefault(sid, []).append((t, it))
    viol = {v["text"]: v["viol"] for v in rep.get("violations", [])}
    n = len(items)
    real: dict = {}
    for _t, it in items.items():
        r = it.get("reality", "?")
        real[r] = real.get(r, 0) + 1

    def _safe(sid: str) -> str:
        return re.sub(r"[^\w.\-]", "_", sid)[:60]

    def _badge(t, it):
        bad = viol.get(t[:48]) or viol.get(t)
        b = (f"<span class='bad'>违宪:{'/'.join(bad)}</span>" if bad else "")
        if it.get("ruler_unanchored"):
            b += "<span class='un'>浮房</span>"
        return b

    def _meta(it):
        cs = it.get("coords") or {}
        return (" ".join(f"{k}<b>{v[0]}</b>∠{v[1]}"
                         for k, v in sorted(cs.items())) or "—")

    # ── 会话下钻页（全文不截断，返回链同目录相对）──
    out = Path(str(out_path)) if out_path else p.parent / f"仓视图_{p.stem}.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    overview = out.name
    for sid, rows in sessions.items():
        body = [f"<h2>🌊 会话 {_h.escape(sid)}（{len(rows)} 条）</h2>",
                f"<a href='{overview}'>← 返回总览</a>"]
        for t, it in sorted(rows, key=lambda x: x[1].get("turn") or 0):
            body.append(
                f"<div class=card><div>{_h.escape(t)}</div>"
                f"<div class=meta>turn {it.get('turn', '?')} ｜ "
                f"{_h.escape(str(it.get('reality', '?')))} ｜ cov "
                f"{it.get('cov', 0)} ｜ {_meta(it)} {_badge(t, it)}</div></div>")
        (out.parent / f"会话_{_safe(sid)}.html").write_text(
            "<!doctype html><meta charset=utf-8><title>会话 "
            + _h.escape(sid) + "</title><style>" + _STYLE + "</style>"
            + "".join(body), encoding="utf-8")

    # ── 总览：簇分组，条目卡带会话相对链接＋锚点 id ──
    cards = []
    for key in sorted(clusters, key=lambda k: (k == "未落位", k)):
        rows = clusters[key]
        cards.append(f"<h3>◈ {key}（{len(rows)} 条）</h3>")
        for t, it in sorted(rows, key=lambda x: -(x[1].get("cov") or 0)):
            src = it.get("source") or ""
            sid = src.split("@")[0]
            turn = src.split("@turn")[-1] if "@turn" in src else ""
            link = (f"<a href='会话_{_safe(sid)}.html'>{_h.escape(sid)}"
                    f"@turn{_h.escape(str(turn))}</a>" if sid != "?"
                    else "无来源")
            rid = text2rid.get(t, -1)
            cards.append(
                f"<div class=card id='e{rid}'><div>{_h.escape(t[:120])}</div>"
                f"<div class=meta>{link} ｜ "
                f"{_h.escape(str(it.get('reality', '?')))} ｜ "
                f"cov {it.get('cov', 0)} ｜ {_meta(it)} {_badge(t, it)}</div></div>")

    # ── 哨兵报警样本区（红灯照人：每条样本可点跳锚）──
    sent_html = []
    if sent:
        sent_html.append("<h2>🛡️ 哨兵报警样本（报而不裁，点击直达条目）</h2>")
        for s in sent:
            sent_html.append(f"<h3>{_h.escape(s['check'])}"
                             f"（{len(s['violations'])} 条）</h3>"
                             f"<div class=meta>{_h.escape(s['hint'])}</div>")
            for v in s["violations"][:12]:
                if isinstance(v, int) and v in rid2text:
                    txt = rid2text[v]
                    sent_html.append(
                        f"<div class=card><a href='#e{v}'>"
                        f"{_h.escape(txt[:100])}</a></div>")
                else:
                    sent_html.append(f"<div class=card>{_h.escape(str(v)[:100])}</div>")

    # ── 未落位候处区（作者说的话没进正账的都在这里，全文可看）──
    raw_html = []
    if raw_items:
        raw_html.append(f"<h2>⏳ 未落位候处（生仓 {len(raw_items)} 条——"
                        "说过的、待二次处理的，全在此列）</h2>")
        for t, it in raw_items.items():
            src = it.get("source") or ""
            sid = src.split("@")[0]
            link = (f"<a href='会话_{_safe(sid)}.html'>{_h.escape(sid)}</a>"
                    if sid and sid != "?" else "无来源")
            raw_html.append(
                f"<div class=card><div>{_h.escape(t[:200])}</div>"
                f"<div class=meta>{link} ｜ "
                f"{_h.escape(str(it.get('reality', '?')))} ｜ cov "
                f"{it.get('cov', 0)} ｜ {_meta(it)} "
                f"{_badge(t, it)}</div></div>")
    head = (f"<h2>🌊 海马体 · {_h.escape(title or p.stem)}</h2>"
            f"<div id=top>正账 <b>{n}</b>｜候处 <b>{len(raw_items)}</b>｜"
            f"会话 <b>{len(sessions)}</b>｜违宪 <b>{rep.get('n_viol', '?')}</b>｜"
            f"哨兵报警 <b>{sum(len(s['violations']) for s in sent)}</b>｜"
            f"现实分布 "
            + " ".join(f"{k}×{v}" for k, v in sorted(real.items()))
            + f"｜生成 {time.strftime('%Y-%m-%d')}"
              "（日粒度：同日重跑零 diff；重跑 view 即最新，"
              "页面组同目录整组搬迁不断链）</div>")
    page = ("<!doctype html><meta charset=utf-8><title>仓视图 "
            + _h.escape(p.stem) + "</title><style>" + _STYLE + "</style>"
            + head + "".join(sent_html) + "".join(cards)
            + "".join(raw_html))
    out.write_text(page, encoding="utf-8")
    return {"out": str(out), "entries": n, "held": len(raw_items),
            "clusters": len(clusters),
            "sessions": len(sessions), "violations": rep.get("n_viol", -1),
            "sentinel": sum(len(s["violations"]) for s in sent)}
