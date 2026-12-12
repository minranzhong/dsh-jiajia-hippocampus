r"""playbook.py —— 剧本层：自定义尺子体系与合作方式的声明式配置。

设计动机：新功能应当**加层而不是改引擎**——底层（坐标/尺系/路由/吸附）
已冻结稳定，自定义整理逻辑若每次都要动引擎，回归风险随功能数线性增长。
本层把"造尺子"与"尺子间合作方式"变成纯数据，实现零侵入扩展。

一个 playbook（剧本）＝一个 json，回答三件事：

  ① `when` —— **界定**：什么样的记忆整理问题归这个流程管
     （调用方读它选路，不需要读引擎源码）；
  ② `rulers` —— **造尺子**：自定义尺纯数据（锚句/档位/radius/role），
     accept 七问照跑，永不进通用冻结注册表——剧本尺只活在剧本里；
  ③ `flows` —— **合作方式**：原语编排（read/pair/export/highdim），
     每步声明输入输出。

尺子分种强制声明（kind ∈ {literal, semantic, code}）：
历史失效模式均为"错种配错机械"（字面向量被长锚句稀释、码向量被
共享前缀退化）——pair 强制字面×语义，错种当场 ValueError。

正交保护（回归锁死）：跑剧本前后冻结注册表**字节级不变**；
产物一律候选（writable=False），永不写回坐标层。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Sequence

from .encoder import NGramEncoder
from .read import read
from .spec import RulerSpec


def load_playbook(path) -> dict:
    """读剧本并当场校验：when/rulers/flows 缺一样＝当场报错，不带病运行。"""
    pb = json.loads(Path(path).read_text(encoding="utf-8"))
    for key in ("name", "when", "rulers", "flows"):
        if key not in pb:
            raise ValueError(f"剧本缺 {key} —— when=界定，rulers=造尺，flows=合作")
    return pb


KINDS = ("literal", "semantic", "code")   # 尺子分种标识（实证确立）


def build_rulers(pb: dict, enc=None):
    """剧本里的尺＝纯数据造尺，accept 七问照跑；不进通用注册表，只活在剧本内。

    **kind 标识**：literal｜semantic｜code——历史上两次失效模式（字面向量被长锚句
    稀释、码向量被共享前缀稀释）根因都是"拿错机械用错种尺"。从此尺子必须
    声明它是什么种，流程用错种当场报错，不许静默出错逻辑。缺省按 literal，
    并在 verdicts 里记 degraded 提示。返回 (specs, verdicts, kinds)。
    """
    e = enc or NGramEncoder()
    specs, verdicts, kinds = [], [], {}
    for raw in pb["rulers"]:
        kind = raw.get("kind", "literal")
        if kind not in KINDS:
            raise ValueError(f"尺 {raw.get('id')} kind={kind!r} 非法（选 {KINDS}）")
        spec = RulerSpec.from_json({k: v for k, v in raw.items() if k != "kind"})
        res = _accept_quiet(spec, e)
        kinds[spec.id] = kind
        verdicts.append({"id": spec.id, "kind": kind,
                         "usable": res["usable"]["level"],
                         "degraded": res.get("degraded")})
        specs.append(spec)
    return specs, verdicts, kinds


def _accept_quiet(spec, enc) -> dict:
    from .gate import accept
    return accept(spec, enc)


def run(pb: dict, texts: Sequence[str], enc=None) -> dict:
    """执行合作方式：flows 逐步跑，产物全是候选（writable=False，L11）。

    原语（只调用既有六层能力）：
      read   ：某把尺读每条文本的落位（读数层）
      pair   ：两把尺的配合——同档＝合票（凝练候选），异档＝对照（分歧点），
               一边测不出＝半开（诚实，不硬判）
      export ：合格条目（有房间号）出仓候选清单——真出仓仍走 vectorlib 的闸门
    """
    e = enc or NGramEncoder()
    specs, verdicts, kinds = build_rulers(pb, e)
    by_id = {s.id: s for s in specs}
    vars_: Dict[str, list] = {}
    var_kind: Dict[str, str] = {}      # 变量来自哪种尺——pair/highdim 用错种当场拦
    trace = []
    for step in pb["flows"]:
        kind = step.get("step")
        if kind == "read":
            sp = by_id[step["ruler"]]
            vars_[step["as"]] = [read(t, sp, e) for t in texts]
            var_kind[step["as"]] = kinds[sp.id]
            trace.append(f"read {step['ruler']}({kinds[sp.id]}) → {step['as']}")
        elif kind == "pair":
            lk, ak = (var_kind.get(step["literal"]), var_kind.get(step["abstract"]))
            if lk != "literal" or ak != "semantic":
                raise ValueError(
                    f"pair 要求 字面尺×语义尺 配合，实际 {lk}×{ak}——"
                    "用错种＝逻辑出错的前门（历史教训：码尺当向量尺、字面当语义）")
            lit, abs_ = vars_[step["literal"]], vars_[step["abstract"]]
            rows = []
            for t, a, b in zip(texts, lit, abs_):
                if a["level"] is not None and b["level"] is not None:
                    if a["level"] == b["level"]:
                        v = f"✓ 合票：两尺同第{a['level']}档——凝练候选成立"
                    else:
                        v = (f"⚖ 对照：字面第{a['level']}档 vs 抽象第{b['level']}档"
                             "——分歧即总结的落差点（信息，不是错误）")
                else:
                    miss = "字面" if a["level"] is None else "抽象"
                    v = f"? 半开：{miss}侧测不出——不硬判（L5）"
                rows.append({"text": t[:40], "literal": a["level"],
                             "abstract": b["level"], "verdict": v})
            vars_[step["as"]] = rows
            trace.append(f"pair {step['literal']}×{step['abstract']} → {step['as']}")
        elif kind == "export":
            rows = vars_[step["from"]]
            ok = [r for r in rows if "合票" in r["verdict"]]
            vars_[step["as"]] = ok
            trace.append(f"export {len(ok)} 条合格候选 → {step['as']}")
        elif kind == "highdim":
            # 高维整理模式（第九层）：按 pair 结果拼码，路由**候选方法列表**
            # ——多候选并列不独选（高维记忆复杂），方法与执行都属于大模型
            from . import highdim as _hd
            mdir = step.get("methods_dir") or pb.get("methods_dir")
            if not mdir:
                raise ValueError("highdim 步骤需要 methods_dir（方法库目录队列）")
            rows = vars_[step["from"]]
            out = []
            for r in rows:
                code = (f"LIT:{r['literal']}|ABS:{r['abstract']}"
                        .replace("None", "?"))
                out.append({"text": r["text"], "code": code,
                            "candidates": _hd.candidates(code, methods_dir=mdir)})
            vars_[step["as"]] = out
            n = sum(len(o["candidates"]) for o in out)
            trace.append(f"highdim {step['from']} → {step['as']}"
                         f"（候选 {n} 个，并列不独选）")
        else:
            raise ValueError(f"未知原语: {kind}（现有：read/pair/export/highdim）")
    return {"playbook": pb["name"], "when": pb["when"], "trace": trace,
            "rulers_check": verdicts, "vars": vars_, "writable": False,
            "note": "产物＝候选与结论；坐标层未动一笔（正交保护）"}


def describe(pb: dict) -> str:
    """人话说明书：界定＋尺子＋合作方式——给别人/AI 看的，不用读源码。"""
    lines = [f"剧本《{pb['name']}》", "什么时候用："]
    lines += [f"  · {w}" for w in pb["when"]]
    lines.append("尺子：")
    for r in pb["rulers"]:
        lines.append(f"  · {r['name']}（{r['id']}）：{list(r['anchors'].values())[0]}"
                     f" →…→ {list(r['anchors'].values())[-1]}")
    lines.append("合作方式：" + " → ".join(s.get("step", "?") for s in pb["flows"]))
    return "\n".join(lines)
