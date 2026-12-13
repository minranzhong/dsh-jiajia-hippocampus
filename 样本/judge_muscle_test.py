r"""judge_muscle_test.py —— 判定肌肉自测（随包可复跑）

两段：①白名单兜底单测（mock _raw，不碰 ollama，秒级）；
②0.5B 探针读数公示（需 ollama 在跑；不在跑则如实跳过）。
用法：python 样本/judge_muscle_test.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from hippo1 import judge_muscle as JM  # noqa

fail = 0
# ① 白名单兜底（mock）
orig = JM._raw
for fake, want in (("是。", "是"), ("否", "否"), ("不确定", "不确定"),
                   ("哎呀这个嘛我觉得差不多吧", "不确定"),
                   ("YES SIR", "不确定"), ("", "不确定")):
    JM._raw = lambda p, timeout=240, model="m", _f=fake: _f
    got = JM.ask("a", "b")
    ok = got == want
    fail += not ok
    print(f"{'✓' if ok else '✗'} mock {fake[:12]!r} → {got}（期 {want}）")
JM._raw = orig

# ② 探针读数公示（0.5B 直指定，不跑全谱）
try:
    good, n = JM.probe("qwen2.5:0.5b")
    print(f"探针 qwen2.5:0.5b: {n}/6 全对={good}"
          f"{'（可守灰带）' if good else '（灰带将交人）'}")
    if JM.LAST_PROBE.get("wrong"):
        print("  错判明细:", JM.LAST_PROBE["wrong"])
except Exception as e:  # noqa: BLE001
    print(f"⊘ 探针跳过（ollama 不在跑？）：{type(e).__name__}")

print("自测:", "全过 ✓" if fail == 0 else f"{fail} 项败 ✗")
sys.exit(1 if fail else 0)
