# -*- coding: utf-8 -*-
"""report.py —— 呈现层：说人话，不堆三角读数

设计方 2026-12-08："输出我不想看到那么多有关 sin 的东西，不然 sin 这个节省注意力
白做了。做好像是大模型那些吐出结果就行。"

**分层纪律**：
  · **数据层**（`read` / `address` / `accept` 的返回值）保留全部证据——
    cos / distance / tan / theta / band / nearest / coord_id 一个不少，供审计与证伪。
  · **呈现层**（本模块）只给结论：落位在哪、为什么没落位。
    距离**只在"没有落位"时出现一次**（因为它是判据），其余三角读数一律不打印。
  · 要全量就加 `--json`，那是给机器和复核用的，不是给人看的。
"""
from __future__ import annotations

from collections import Counter
from typing import Dict, List, Optional, Sequence

DASH = "—"


def _gap(rec: dict) -> Optional[float]:
    """没有落位时，离最近的那扇门还差多少（唯一一个允许出现的距离数字）。"""
    ds = [v["distance"] for v in (rec.get("room_evidence") or {}).values()]
    ds += [v["distance"] for v in (rec.get("evidence") or {}).values()]
    return round(min(ds), 2) if ds else None


def _hits(rec: dict, labels: Optional[Dict[str, str]] = None) -> List[str]:
    labels = labels or {}
    out = []
    for sid, lvl in {**(rec.get("room") or {}), **(rec.get("rooms") or {})}.items():
        if lvl is not None:
            out.append(f"{labels.get(sid, sid)} 第{lvl}档")
    return out


def line(rec: dict, labels: Optional[Dict[str, str]] = None) -> str:
    """一条记忆的落位，一行。"""
    hits = _hits(rec, labels)
    text = (rec.get("text") or "")[:30]
    if hits:
        return f"  {'、'.join(hits):<24} {text}"
    g = _gap(rec)
    tail = f"（离门 {g}）" if g is not None else ""
    return f"  {DASH:<24} {text} {tail}"


def brief_address(addr: dict, labels: Optional[Dict[str, str]] = None) -> str:
    s = addr["summary"]
    out = [f"上架 {s['total']} 条 · 有坐标 {s['absorbed']} 条 · "
           f"无坐标 {s['unabsorbed']} 条"]
    if s.get("empty"):
        out[0] += f" · 空行 {s['empty']}"
    out.append("")
    out.extend(line(r, labels) for r in addr["records"])
    if s["unabsorbed"]:
        out.append("")
        out.append(f"无坐标的 {s['unabsorbed']} 条不是失败：它们离主流向量远，"
                   "按纪律不硬塞，交给造房子流程。")
    return "\n".join(out)


def brief_read(readings: Sequence[dict],
               labels: Optional[Dict[str, str]] = None) -> str:
    labels = labels or {}
    out = []
    for r in readings:
        name = labels.get(r["spec"], r["spec"])
        if r["level"] is not None:
            out.append(f"'{r['text']}' → {name} 第{r['level']}档")
        else:
            why = r["reasons"]["level"]
            extra = f"，离门 {r['distance']}" if why == "outside-radius" else ""
            out.append(f"'{r['text']}' → {name} 无落位（{why}{extra}）")
    return "\n".join(out)


def brief_accept(res: dict) -> str:
    marks = " ".join(
        f"{k.split('_')[0]}{'✓' if v['pass'] else '✗'}"
        for k, v in res["checks"].items())
    lvl, pos = res["usable"]["level"], res["usable"]["pos"]
    # 判词只看"能不能发房间号"：A2 成梯不过只降级档内细分，尺照样能用
    verdict = ("可用" if (lvl and pos) else
               "可发房间号" if lvl else "不可用")
    head = (f"{res['name']}  {verdict}"
            f"（房间号 {'✓' if lvl else '✗'} / 档内细分 {'✓' if pos else '✗'}）")
    out = [head, f"  七问：{marks}"]
    for k, v in res["checks"].items():
        if v["pass"]:
            continue
        detail = (v.get("violations") or v.get("clashes") or v.get("misses")
                  or v.get("leaks") or v.get("problems") or v.get("hits") or "")
        out.append(f"  {k}：{detail}")
        if k == "A2_成梯":
            out.append("        └ 只影响档内细分，**房间号不受影响**")
    return "\n".join(out)


def brief_house(node: dict, depth: int = 0) -> str:
    pad = "  " * depth
    s = node["summary"]
    out = [f"{pad}{node['id']}  入住 {s['settled']} · 孤儿 {s['orphans']}"]
    for r in node["settled"]:
        out.append(f"{pad}  ✓ {r['room_short'] if r.get('room_short') else ''} "
                   f"{(r['text'] or '')[:26]}")
    for r in node["orphans"]:
        out.append(f"{pad}  {DASH} {(r['text'] or '')[:26]}（不硬塞）")
    for rej in s.get("rejected_clusters", []):
        out.append(f"{pad}  拒造房 {rej['cluster']} 簇（{rej['members']} 条）："
                   f"{rej['why']}")
    for ch in node["children"]:
        out.append(brief_house(ch, depth + 1))
    return "\n".join(out)


def brief_route(res: dict) -> str:
    if res["reference"]:
        refs = "、".join(f"{h['name']} 第{h['level']}档" for h in res["reference"])
        return f"'{res['text']}' → {refs}   [{res['room_short']}]"
    return (f"'{res['text']}' → 无落位：通用房子接不住，"
            "该走造房子流程（不硬塞）")


def brief_activity(rel: dict, infs: Sequence[dict], sm: dict) -> str:
    """活动层三件事的人话摘要：尺间组织 / 推理 / 熔炼。"""
    s = rel.get("summary", {})
    out = [f"尺间关系（{rel['corpus']} 条语料 × {len(rel['rulers'])} 把尺）："
           f"共变 {s.get('共变', 0)} · 正交 {s.get('正交', 0)} · "
           f"弱相关 {s.get('弱相关', 0)} · 样本不足 {s.get('样本不足', 0)}"]
    covary = [p for p in rel["pairs"] if p["verdict"] == "共变"][:5]
    if covary:
        for p in covary:
            out.append(f"  共变 {p['pair'][0]}×{p['pair'][1]}  r={p['r']}"
                       f"（{p['n']} 条有效样本）")
    else:
        out.append("  无共变对：这些尺彼此独立，各自量各自的维度")
    out.append("")
    out.append(f"推理（{len(infs)} 条记忆）：")
    for i in infs[:8]:
        out.append(f"  {i['结论']}")
        out.append(f"      ← {i['text']}")
    if len(infs) > 8:
        out.append(f"  …其余 {len(infs) - 8} 条略")
    out.append("")
    out.append(f"熔炼：{len(sm['candidates'])} 个新锚候选"
               f"（{sm['rooms']} 个房间有落位，门槛 support≥{sm['min_support']}）")
    for c in sm["candidates"][:5]:
        out.append(f"  {c['room']} ×{c['support']} → "
                   f"候选锚『{c['candidate_anchor'][:26]}』")
    out.append("")
    out.append("活动层产物不写回坐标层：熔炼候选要生效，须人工 register + freeze。")
    return "\n".join(out)


def brief_registry(reg, only: Optional[str] = None) -> str:
    def _grade(en):
        return en.to_spec().grade_cn   # 通用/长期/临时（12-11 身份层）
    if only:
        en = reg.call(only)
        if en is None:
            return f"注册表里没有『{only}』——没登记的尺等于不存在。"
        sp = en.to_spec()
        extra = ""
        if sp.grade_eff == "longterm":
            extra = (f"\n  长期凭据：设计={sp.designed_by or '?'} "
                     f"标准向量参照 {len(sp.std_vectors)} 项")
        return (f"{en.name}（{en.id}）  [{_grade(en)}] · {en.owner} · "
                f"{en.frame}\n"
                f"  概念：{en.concept}\n"
                f"  身份：encoder={en.coord_id.get('encoder')} "
                f"anchor={en.coord_id.get('anchor')} "
                f"origin={en.coord_id.get('origin')}" + extra)
    enc_fp = next((e.coord_id.get("encoder") for e in reg.entries.values()), "?")
    frozen = sum(1 for e in reg.entries.values()
                 if str(e.coord_id.get("origin", "")).startswith("frozen"))
    g_cnt = Counter(_grade(e) for e in reg.entries.values())
    out = [f"注册表 {len(reg.entries)} 把（通用{g_cnt.get('通用', 0)}·"
           f"长期{g_cnt.get('长期', 0)}·临时{g_cnt.get('临时', 0)}） · "
           f"通用轴 {len(reg.axes)} 根 · "
           f"encoder {enc_fp} · 原点已冻结 {frozen}/{len(reg.entries)}"]
    for en in reg.entries.values():
        out.append(f"  {en.id:<4} {en.name:<12} [{_grade(en)}] "
                   f"{en.owner:<9}{en.concept}")
    return "\n".join(out)
