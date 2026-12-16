r"""sentinel.py —— 第十四层·画像哨兵（organize 输出的算术体检）

定位（哥哥定档）：管线扩展到新档案格式时，未知的壳/缺的状态无法预知，
但**它们离开管线后都会在输出分布上留下异常**。哨兵不分类、不改判、
不碰 organize——只跑六条算术断言，把"疑似新态"连样本 rid 一起报出来，
由人/慢路裁决是否登记新状态。报而不裁（与 micro"升级只传话"同族纪律）。

六条断言＝本项目十轮事故的机械化（每条背后都是一次真实打脸）：
  C1 壳残留    库里出现壳特征串          （v3 壳尸体、v5 reminder 事故）
  C2 回显残留  库条目与 echo 行重复       （v4 echo 形同虚设事故）
  C3 节律嫌疑  同文高频出现却未被吞       （1.0 注入块的最初发现法）
  C4 异体正文  中文会话库里躺着英文主导段 （v5 协议块体事故）
  C5 刀口复检  覆盖恰在 0.25-0.35 走刀口 （v8/v9 假红全在这一带现形）
  C6 空壳核    核文本过短/纯符号          （空壳段不产条目纪律的反查）
"""
from __future__ import annotations

import re
from typing import Dict, List

SHELL_RESIDUE = re.compile(
    r"runtime-memory-file|<memory_system|system-reminder|"
    r"available_skills|Current runtime context|MNEMON RUNTIME|"
    r"^\s*§\s*$|</\w[\w-]*>")
CJK = re.compile(r"[\u4e00-\u9fff]")
SYMBOL_ONLY = re.compile(r"^[\W_]+$", re.UNICODE)


def check(rows: List[dict], cores: List[dict],
          sem=None) -> List[Dict]:
    """六断言体检。返回违规报告（空表＝这批干净）。"""
    rep: List[Dict] = []
    echo_texts = {r["text"] for r in rows if r.get("disp") == "echo"}

    v = [c["rid"] for c in cores if SHELL_RESIDUE.search(c["text"])]
    rep.append({"check": "C1壳残留", "violations": v,
                "hint": "疑似漏登记的壳/闭标进了库——查 S2/S3 规则表"})

    v = [c["rid"] for c in cores if c["text"] in echo_texts]
    rep.append({"check": "C2回显残留", "violations": v,
                "hint": "记忆回显冒充对话——查壳栈是否建立"})

    # C3 节律：同文出现≥5次且从未被标 shell/echo/block/dup
    from collections import Counter
    cnt = Counter(r["text"] for r in rows
                  if r.get("disp") not in ("shell", "echo", "block",
                                            "exec", "dup"))
    v = [t[:60] for t, n in cnt.items() if n >= 5]
    rep.append({"check": "C3节律嫌疑", "violations": v,
                "hint": "高频同文未消化＝疑似未登记的结构壳"})

    v = [c["rid"] for c in cores
         if len(CJK.findall(c["text"])) / max(1, len(c["text"])) < 0.10]
    rep.append({"check": "C4异体正文", "violations": v,
                "hint": "英文主导段在库里——疑似协议/转印体漏判"})

    v = [c["rid"] for c in cores
         if sem is not None and 0.25 <= sem.coverage(c["text"]) <= 0.35]
    rep.append({"check": "C5刀口复检", "violations": v,
                "hint": "覆盖走刀口——假红/假绿高发带，抽 2 条人眼看"})

    v = [c["rid"] for c in cores
         if len(c["text"].strip()) < 10 or SYMBOL_ONLY.match(c["text"])]
    rep.append({"check": "C6空壳核", "violations": v,
                "hint": "空/纯符号条目——上游剥离过度或空壳判定漏"})

    # C7 慢路复核清单（P9 立教补装）：路2 节律壳与 chain-heavy 深链壳
    # 不许无声沉淀——判宽无妨，但必须出现在这里等人/AI 复核。
    v = [r["text"][:60] for r in rows
         if r.get("unconfirmed")
         or (r.get("chain_heavy") and r.get("disp") == "shell")]
    rep.append({"check": "C7慢路复核", "violations": v,
                "hint": "路2 判壳待确认清单——错判不许沉淀，复核后升格或改判"})

    return [r for r in rep if r["violations"]]


def verdict(report: List[Dict]) -> str:
    """呈现层人话（哨兵只报，判决在人）。"""
    if not report:
        return "六项体检全过：这批输出没有已知异常形态。"
    lines = [f"哨兵报警 {len(report)} 项（报而不裁，样本待人工/慢路看）："]
    for r in report:
        s = r["violations"]
        shown = ", ".join(str(x) for x in s[:6]) + ("…" if len(s) > 6 else "")
        lines.append(f"  {r['check']} ×{len(s)}（{shown}）— {r['hint']}")
    return "\n".join(lines)
