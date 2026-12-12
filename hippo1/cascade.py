r"""cascade.py —— 触发环：整理→识别→压缩→推理→再循环。

对应生物海马体的高频高维整理；普通整理由通用尺分类承担（registry 层），
本模块负责深度整理的闭环调度。

核心设计——为什么必须把读数压缩成字母码：
自然语言对 n-gram 表征近乎失明（相似度被长文本稀释），但码串是
短文本精确匹配——**码空间是字面尺的主场**。因此语义判定的输入
不是句子本身，而是读数编码：

    字面高频遍历 → 读数（哪把尺第几档）
      → 压缩成字母码（"G4:4|L1:2"）
      → 规则表推理（码→整理档位：普通/规矩级/原理级，高档优先）
      → 档位并入码 → 码变再循环，码不变即收敛（≤rounds）
      → 档位未识别 → 二遍队列（flush_pending 补遍历重新理解）

两条机械规则（均由失效模式反推得出，有回归锁）：
  · 识别用词典（ACT_LEX）不用向量——识别的本相是包含判断；
  · 码推理用规则表（CODE_RULES）不用向量——码串共享前缀，
    相似度判定会退化成一档。

容错原则：漏掉的模式不纠正单次答案，而是安排重遍历——
错过不致命，补遍历才是海马式容错。
"""
from __future__ import annotations

from typing import List, Optional, Sequence

from .encoder import NGramEncoder
from .read import read
from .spec import RulerSpec

# 动作识别＝**词典匹配**，不是向量相似度（实证发现：n-gram cos 被长锚句稀释，
# "正交原理"两个词命中整句锚只算出 0.17）。"标签识别到这是整理"的本相是查词典：
# 确定性、零成本、档位取命中词的最高档。识别用词典，推理用码尺——各层本分。
ACT_LEX = {
    1: ["事情", "记录", "案例"],
    2: ["整理", "分类", "登记", "归档"],
    3: ["描述", "总结", "概括", "凝练", "说明"],
    4: ["规矩", "铁律", "必须", "严禁", "标准", "界定", "冻结", "保护"],
    5: ["原理", "正交", "本质", "跨域", "底层", "语义", "推理", "循环", "压缩"],
}


def scan_actions(text: str):
    """动作识别：命中词表最高档→("ORG_ACT", 档)；全不中→None。"""
    best = None
    for lv in sorted(ACT_LEX):
        if any(w in text for w in ACT_LEX[lv]):
            best = lv
    return ("ORG_ACT", best) if best else None

# 整理语义尺（码尺）＝**规则表**，不是向量相似度（实证发现：码串共享
# "ORG_ACT:"前缀，n-gram 把一切稀释成档 2）。对结构化码，推理的正确形态
# 是查表——这正是"抽象↔字面"换算的反腿：字面码→规则→语义档位。
# 表＝数据（正交：改判档只改表，不动代码）。
CODE_RULES = {5: "ORG_ACT:5", 4: "ORG_ACT:4", 3: "ORG_ACT:3", 2: "ORG_ACT:2"}

VERDICT = {1: "未识别——进待二遍队列", 2: "普通整理（通用尺子分类即可）",
           3: "描述性整理（普通）", 4: "规矩级整理（高维：值得路由剧本）",
           5: "原理级整理（高维：底层原理候选）"}


def reason_code(code: str) -> int:
    """码尺推理：高优先判（原理级压过规矩级），无命中＝1 未识别。"""
    for lv in (5, 4, 3, 2):
        if CODE_RULES[lv] in code:
            return lv
    return 1


def compress(readings: List[tuple]) -> str:
    """压缩：读数清单 → 字母码（按尺排序去重，稳定可匹配）。"""
    return "|".join(f"{sid}:{lv}" for sid, lv in sorted(readings)) or "NONE"


def scan_literal(text: str, specs: Sequence[RulerSpec], enc) -> List[tuple]:
    """整理＋识别：先词典动作识别（标签识别），再高频遍历通用尺。
    全部落位读数都收（不竞选，各报各的）。"""
    out = []
    act = scan_actions(text)
    if act:
        out.append(act)
    for sp in specs:
        r = read(text, sp, enc)
        if r["level"] is not None:
            out.append((sp.id, r["level"]))
    return out


def cascade(text: str, lit_specs: Sequence[RulerSpec],
            enc=None, rounds: int = 3,
            pending: Optional[list] = None) -> dict:
    """触发环主入口：整理→识别→压缩→推理→再循环；未识别进二遍队列。"""
    e = enc or NGramEncoder()
    code = ""
    prev_code = None
    level = None
    history = []
    for i in range(rounds):
        readings = scan_literal(text, lit_specs, e)
        code = compress(readings)
        level = reason_code(code)          # 推理：码尺查规则表＝对读数向量做语义理解
        history.append({"round": i + 1, "code": code, "org_level": level})
        code = f"{code}|ORG:{level}"       # 档位并入码——下轮码会变，逼出再循环
        if code == prev_code:              # 码不变＝收敛
            break
        prev_code = code
    converged = (code == prev_code)
    # 进二遍队列的条件＝**档位未识别**（档 1 或 None），不是"没收敛"——
    # 收敛到"无人认领"仍要重遍历：错过不要紧，补上才是海马体
    if (level is None or level == 1) and pending is not None:
        pending.append({"text": text[:60], "code": code})
    return {"text": text[:50], "final_code": code, "org_level": level,
            "verdict": VERDICT.get(level, "测不出——不硬判"),
            "rounds": len(history), "converged": converged,
            "history": history,
            "route": ("普通整理：18 轴分类已够" if level in (2, 3) else
                      "高维整理：路由剧本/原理候选区" if level in (4, 5) else
                      "待二遍：consolidate 态补遍历重新理解")}


def flush_pending(pending: list, lit_specs: Sequence[RulerSpec],
                  enc=None) -> List[dict]:
    """二遍处理（consolidate 态调用）：漏识别的模式重新遍历理解。"""
    out = []
    for item in list(pending):
        r = cascade(item["text"], lit_specs, enc=enc, pending=None)
        out.append(r)
    pending.clear()
    return out
