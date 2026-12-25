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
import time
import urllib.error
import urllib.request
from pathlib import Path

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


def ask(a: str, b: str, model: str = "qwen2.5:0.5b",
        dims: list | None = None) -> str:
    """白名单兜底判定：非 是/否/不确定 开头一律不确定（gear5 交人）。
    dims＝临时决策预案（项目约定（12-14））：按场景重要性选定的优先
    检索维度，注入 prompt 使判定沿这些维度推理——临时、会话级、
    不落盘不进尺系，输出侧须明示。"""
    prompt = PROMPT.format(a=a[:100], b=b[:100])
    if dims:
        prompt += "\n优先沿这些维度判断（其余维度差异忽略）：" + \
                  "、".join(dims)
    try:
        ans = _raw(prompt, model=model)[:6]
    except (urllib.error.URLError, OSError, ValueError):
        return "不确定"
    for v in VALID:
        if ans.startswith(v):
            return v
    return "不确定"


def dims_note(dims: list) -> str:
    """prompt 尾注片段（供 cli 闭包拼接到 consult 的判定 prompt）。"""
    if not dims:
        return ""
    return ("\n优先沿这些维度判断（其余维度差异忽略）："
            + "、".join(dims))


def probe_majority(model: str = "qwen2.5:0.5b", rounds: int = 3,
                   need: int = 2) -> tuple[bool, list]:
    """多数决探针预案（项目约定（12-14））：probe 跑 rounds 轮，
    全对轮数 ≥ need 才许上任——对抗单轮随机波动（实测同配置
    先后 5/6 与 6/6）。返回 (上任?, 各轮读数)。"""
    reads = []
    wins = 0
    for _ in range(rounds):
        good, n = probe(model)
        reads.append(n)
        wins += good
    return wins >= need, reads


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


def _cache_path() -> Path:
    p = Path(__file__).resolve().parent.parent / ".hippo_work"
    p.mkdir(parents=True, exist_ok=True)
    return p / "judge_muscle_cache.json"


def muscle(cache_hours: float = 6.0):
    """谱探＋多数决上任，结果缓存 cache_hours 小时（consult 每次
    调用不重付探针成本——12-14 实测无缓存版 54 推断/次直接超时）。
    缓存含 model/时间/探针读数；过期或读坏＝重探（坏缓存自愈）。"""
    cp = _cache_path()
    if cp.is_file():
        try:
            d = json.loads(cp.read_text("utf-8"))
            age = time.time() - d.get("ts", 0)
            if 0 <= age < cache_hours * 3600 and d.get("model"):
                LAST_PROBE.update({"model": d["model"],
                                   "reads": d.get("reads"),
                                   "from_cache": True})
                return lambda prompt: _ask_prompt(prompt, d["model"])
        except (OSError, ValueError):
            pass                      # 坏缓存＝重探
    try:
        urllib.request.urlopen("http://127.0.0.1:11434/api/tags",
                               timeout=5)
    except (urllib.error.URLError, OSError):
        LAST_PROBE.clear()
        return None
    tried = []
    for model in CANDIDATES:
        good1, n = probe(model)       # 单轮初选
        tried.append(f"{model}:{n}/6")
        if good1:
            good, reads = probe_majority(model)   # 多数决确认
            tried[-1] += f"→多数决{reads}"
            if good:
                LAST_PROBE.update({"model": model, "tried": tried,
                                   "reads": reads})
                try:
                    cp.write_text(json.dumps(
                        {"model": model, "reads": reads,
                         "ts": time.time()}, ensure_ascii=False), "utf-8")
                except OSError:
                    pass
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

