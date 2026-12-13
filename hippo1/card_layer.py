r"""card_layer.py —— 经验牌层机制件（第二十九层·应用环）

牌层＝导航资产的正交层（记忆层管条目、牌层管"经验的结晶"）。
本件给牌层补上缺失的一半：**使用记录**——牌出生时 reality=
待应用，被真实召回命中一次记一次（count/last_hit），
"看应用链不看声明"从记忆条目平移到经验牌。

资产分家自检：机制随包，数据不随包——牌层文件路径由调用方
传入（--layer），包内默认落 .hippo_work/cards.json 工作区；
每个接入方的牌长在自己的库里。

接口：
    load(path) -> dict
    hit(layer, query, enc, topk) -> [(cid, score, card)]  磁铁候选
    mark(cards_dict, cids) -> 写回 reality/count/last_hit（原子写）
判别力边界沿用外部库校准结论：磁铁短查询间隔小，hit 只报候选，
采信与写回由调用方显式触发（--apply 才写，默认 dry-run）。
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from .encoder import cosine


def load(path: str | Path) -> dict:
    p = Path(path)
    if not p.is_file():
        return {"schema": "hippo1-cards-layer/1.0", "cards": {}}
    return json.loads(p.read_text("utf-8"))


def save(path: str | Path, layer: dict) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(layer, ensure_ascii=False, indent=1), "utf-8")
    os.replace(tmp, p)


def hit(layer: dict, query: str, enc, topk: int = 3):
    """磁铁 top-k 候选（报而不裁：分数随行，采信看原文）。"""
    qv = enc.encode(query)
    rows = []
    for cid, c in layer.get("cards", {}).items():
        av = c.get("锚向量")
        if not av:
            continue
        v = enc.encode(c.get("牌", "")) if len(av) != len(qv) else av
        # 锚向量与查询同维才比（维度诚实）；存样维数不符即现算
        rows.append((cosine(qv, v), cid, c))
    rows.sort(key=lambda r: -r[0])
    return rows[:topk]


def mark(layer: dict, cids: list) -> dict:
    """写回应用记录：reality=已应用、count+1、last_hit 时间戳。"""
    now = time.strftime("%F %T")
    changed = {}
    for cid in cids:
        c = layer.get("cards", {}).get(cid)
        if not c:
            continue
        c["reality"] = "已应用"
        c["apply_count"] = c.get("apply_count", 0) + 1
        c["last_hit"] = now
        changed[cid] = c["apply_count"]
    return changed
