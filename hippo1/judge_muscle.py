r"""judge_muscle.py —— 灰带判定肌肉（consult gear3 的实现侧）

consult 的五档路由里 gear3（灰带）需要一个小模型裁"是否一回事"。
本件是那块肌肉的正式组件（此前内联在 cli，12-13 组件化）：

  PROMPT   ＝ judge_calibrate.py 校准过的格式（prompt 也是工程件）
  ask()    ＝ 白名单兜底：只认 是/否/不确定 开头，其余一律
              "不确定"（外部经验同构：输出靠示例强约束＋校验
              兜底——垃圾答落 gear4 误判"无关"是老内联版的真病）
  probe()  ＝ 3 正 3 负校准探针，全对才许守灰带（校准纪律：
              判定引擎自己先被判定）
  muscle() ＝ 探活 11434＋probe 通过才返回 callable，否则 None
              （consult 收到 None 如实报 gear5 交人，不硬裁）

纪律：内核不直连进程之外的任何云；温度 0、num_predict 4、
stop 句号——判定要短要稳要可复现。

校准读数与边界（12-13 夜班实测，如实档）：
- 谱探：qwen3.8:latest 0/6、deepseek-r1:8b 0/6（大模型不跟一字
  约束，num_predict 截断成白名单外碎片——判定 prompt 是模型
  适配的工程件，不通用）；qwen2.5:0.5b 6/6 上任。
- 探针有随机波动：同配置先后出现 5/6 与 6/6（ollama temp0 不
  保证逐位确定）——闸状态每次 muscle() 重评，波动接受并公示；
  若未来出现"时开时锁"困扰，改多数决探针（3 轮 2 胜）再校准。
- gear3 验证矩阵：判是✓（灰带同义案 0.5B 答是→命中）、
  判否✓×2、不确定兜底✓（白名单单测）。
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

PROMPT = ("判断两句话是否说同一件事（改述/换词同义也算同一件事）。"
          "只回答一个字。\n"
          "例：「把端口改成3080」与「调整端口号」→是；"
          "「红烧肉做法」与「记忆入仓」→否。\n"
          "话A：{a}\n话B：{b}\n回答（是/否）：")
VALID = ("是", "否", "不确定")
# 判定肌候选谱（12-13 夜班轮2）：从大到小探，探针全对者上任；
# r1 系 think 污染会被白名单兜底成"不确定"→探针自然淘汰，安全
CANDIDATES = ("qwen3.8:latest", "deepseek-r1:8b", "qwen2.5:0.5b")

POS = [("把端口从3090改到3080然后重启服务", "服务端口调整后需要重新启动"),
       ("重复灌同一条内容不会产生两份账", "同一记忆入仓两次不会双记账"),
       ("整理好的记忆才能进正账仓库", "过完闸的内容才允许写入正式库")]
NEG = [("红烧肉怎么做才入味", "记忆重复灌入会不会两份账"),
       ("今天天气适合跑步吗", "向量编码之后无法反推原文"),
       ("股票分红税务怎么处理", "端口改完要重启吗")]


def _raw(prompt: str, timeout: int = 240, model: str = "qwen2.5:0.5b") -> str:
    body = json.dumps({"model": model, "prompt": prompt,
                       "options": {"temperature": 0, "num_predict": 4,
                                   "stop": ["。", "．", "."]},
                       "stream": False}).encode()
    req = urllib.request.Request("http://127.0.0.1:11434/api/generate",
                                 body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())["response"].strip()


def ask(a: str, b: str, model: str = "qwen2.5:0.5b") -> str:
    """白名单兜底判定：非 是/否/不确定 开头一律不确定（gear5 交人）。"""
    try:
        ans = _raw(PROMPT.format(a=a[:100], b=b[:100]), model=model)[:6]
    except (urllib.error.URLError, OSError, ValueError):
        return "不确定"
    for v in VALID:
        if ans.startswith(v):
            return v
    return "不确定"


def probe(model: str = "qwen2.5:0.5b") -> tuple[bool, int]:
    """3 正 3 负校准探针。返回 (全对?, 对数)；错判明细留 LAST_PROBE。"""
    ok = 0
    wrong = []
    for a, b in POS:
        got = ask(a, b, model)
        if got == "是":
            ok += 1
        else:
            wrong.append((a[:14], b[:14], got))
    for a, b in NEG:
        got = ask(a, b, model)
        if got == "否":
            ok += 1
        else:
            wrong.append((a[:14], b[:14], got))
    LAST_PROBE.update({"model": model, "ok": ok == 6, "n": ok,
                       "wrong": wrong})
    return ok == 6, ok


LAST_PROBE: dict = {}


def muscle():
    """谱探：CANDIDATES 从大到小，探针全对者上任；全不过则 None
    （consult 如实交人）。探针读数留 LAST_PROBE 供展示。"""
    try:
        urllib.request.urlopen("http://127.0.0.1:11434/api/tags",
                               timeout=5)
    except (urllib.error.URLError, OSError):
        LAST_PROBE.clear()
        return None
    tried = []
    for model in CANDIDATES:
        good, n = probe(model)
        tried.append(f"{model}:{n}/6")
        if good:
            LAST_PROBE["tried"] = tried
            return lambda prompt: _ask_prompt(prompt, model)
    LAST_PROBE["tried"] = tried
    return None


def _ask_prompt(prompt: str, model: str) -> str:
    """consult 注入接口：吃完整 prompt（含话A/话B），吐白名单答案。"""
    try:
        ans = _raw(prompt, model=model)[:6]
    except (urllib.error.URLError, OSError, ValueError):
        return "不确定"
    for v in VALID:
        if ans.startswith(v):
            return v
    return "不确定"

