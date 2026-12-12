r"""highdim.py —— 高维整理层：方法库目录队列（方法由大模型撰写）。

分工原则（正交，各层本分）：
  · **方法内容＝大模型写的自然语言说明书**：每个方法一个 json，
    steps 是给模型读的推理流程，不是给 Python 执行的代码——
    推理者本来就该是大模型，引擎不硬编码推理；
  · **目录＝注册队列**：新办法＝新文件，落盘即在册（加方法不动引擎，
    正交保护自指）；
  · **引擎＝邮差**：candidates(code) 按读数码路由**候选列表**——
    高维记忆复杂，多候选并列、fit 排序、不独选不竞选；
    大模型选一个照 steps 执行，产物永远是候选（writable=False）。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import List, Optional


def load_methods(methods_dir) -> List[dict]:
    """扫方法目录：每个 *.json 一个方法，坏文件跳过留痕（不静默）。"""
    out, skipped = [], []
    for p in sorted(Path(methods_dir).glob("*.json")):
        try:
            m = json.loads(p.read_text(encoding="utf-8"))
        except (ValueError, OSError) as e:
            skipped.append({"file": p.name, "why": type(e).__name__})
            continue
        if not all(k in m for k in ("id", "name", "when_code", "steps")):
            skipped.append({"file": p.name, "why": "缺字段 id/name/when_code/steps"})
            continue
        m["_source"] = p.name
        out.append(m)
    out_meta = {"_skipped": skipped}
    load_methods.last_skipped = out_meta["_skipped"]   # 留痕可查，不静默蒸发
    return out


def register(method: dict, methods_dir) -> Path:
    """新办法＝新文件（落盘即入队，引擎零改动）。"""
    for k in ("id", "name", "when_code", "steps"):
        if k not in method:
            raise ValueError(f"方法缺 {k}")
    dest = Path(methods_dir) / f"法_{method['id']}.json"
    tmp = dest.with_suffix(".tmp")
    tmp.write_text(json.dumps(method, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    tmp.replace(dest)
    return dest


def candidates(code: str, methods: Optional[List[dict]] = None,
               methods_dir=None) -> List[dict]:
    """按读数码路由候选方法列表——多候选并列（高维记忆复杂，不独选）。

    when_code 是模式串（如 "ORG:5"）：码里含它，该法入候选；
    fit＝命中词数（简单确定性排序，推理留给大模型）。
    """
    if methods is None:
        if methods_dir is None:
            raise ValueError("要么给 methods，要么给 methods_dir")
        methods = load_methods(methods_dir)
    out = []
    for m in methods:
        pats = [p.strip() for p in m["when_code"].split("|") if p.strip()]
        hits = [p for p in pats if p in code]
        if hits:
            out.append({"id": m["id"], "name": m["name"], "fit": len(hits),
                        "matched": hits, "steps": m["steps"],
                        "output": m.get("output", "高维整理产物（候选）"),
                        "source": m.get("_source", "?")})
    out.sort(key=lambda x: -x["fit"])
    return out


def describe_candidates(cands: List[dict]) -> str:
    """人话候选清单（给大模型/设计方看的，不吐内部结构）。"""
    if not cands:
        return "此码无候选高维法——回 cascade 二遍队列，或新写一个方法入目录"
    lines = [f"高维整理候选 {len(cands)} 个（并列不独选）："]
    for i, c in enumerate(cands, 1):
        lines.append(f"  {i}. 《{c['name']}》 命中{c['matched']}")
        for s in c["steps"]:
            lines.append(f"       · {s}")
        lines.append(f"       产出：{c['output']}")
    return "\n".join(lines)
