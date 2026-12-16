r"""T4 云端旁路调用模板（佳佳写法骨架，出处 cloud_audit.py 真件）

纪律：vault 正主取钥/密钥只打尾号/台账 jsonl/temperature=0+stop/
先预热再循环/拒绝开放式 prompt。
"""
import json
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, r"<本机路径>"
                   r"\Jiajia_Local_Sovereignty\04_NERVES\jiajia_agent")
from vault_tokens import get_tokens  # noqa

LED = Path(r"<本机路径>"
           r"\Jiajia_Local_Sovereignty\02_BRAIN\cloud_calls.jsonl")


def call(prompt, model="deepseek-chat", max_tok=1500, sys_role=None):
    key = get_tokens().get("DEEPSEEK_API_KEY")
    if not key:
        raise SystemExit("[拒绝] 无活钥（只走 vault 三源，不自造读取路径）")
    body = json.dumps({
        "model": model,
        "messages": ([{"role": "system", "content": sys_role}]
                     if sys_role else [])
        + [{"role": "user", "content": prompt}],
        # 纪律 temp0_stop：判定类一律低温；开放式提问是野答之源
        "temperature": 0, "max_tokens": max_tok,
    }).encode()
    req = urllib.request.Request("https://api.deepseek.com/chat/completions",
                                 body, {"Content-Type": "application/json",
                                        "Authorization": "Bearer " + key})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=300) as r:
        d = json.loads(r.read())
    # 纪律 ledger＋key_never_shown：记尾号不记值，旁路必自带台账
    with open(LED, "a", encoding="utf-8") as f:
        f.write(json.dumps({
            "at": time.strftime("%F %T"), "model": model,
            "seconds": round(time.time() - t0, 1),
            "usage": d.get("usage"), "key_tail": key[-4:],
        }, ensure_ascii=False) + "\n")
    return d["choices"][0]["message"]["content"]


if __name__ == "__main__":
    # 纪律 warmup_first：进批量前先一发预热（冷启动超时教训在册）
    call("回复：ok", max_tok=8)
    # ── TASK 段：把批量 prompt 列表放这，串行跑，主对话不占 ──
    # for q in QS: print(call(q))
