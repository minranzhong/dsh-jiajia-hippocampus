r"""pool_two_state.py —— 方向池两态改造（随包脱敏版）

纪律：**新东西出生只配当猜想，身份由验证给，不由生成给**。

  official（正牌）：人批或深度推理转正的方向——进 distill_loop 正式轮转、计覆盖率；
  blueprint（蓝图）：神经自生未验证——只走影子吸附（记命中到蓝图台账），
                    不进正式路由、不写冻仓；
  转正＝影子命中≥门槛 → 深度推理（说得通＋不撞正牌）；
  退役＝蓝图长期零命中批量清（它本就没参与正式整理）。

随包脱敏版：数据根默认＝插件内 工作区/，可用 HIPPO_SCRIPT_DATA 覆盖；用户自备方向池。
"""
import json
import os
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = HERE.parents[1]
DATA = Path(os.environ.get("HIPPO_SCRIPT_DATA") or (PKG / "工作区"))
POOL = DATA / "判据" / "账目" / "direction_pool.json"

OFFICIAL = [
    "接口契约与读码验证", "异体验证与对账", "环境与依赖疑点",
    "版本与文档对齐", "数据与配置治理", "测试与复现方法",
    "流程与状态机设计", "知识整理与分发纪律", "工具链与自动化",
]

def main():
    if POOL.is_file():
        old = json.loads(POOL.read_text("utf-8"))
        fresh = [d for d in old.get("directions", []) if d not in OFFICIAL]
    else:
        fresh = []

    pool = {
        "schema": "hippo1-direction-pool/2.0 两态",
        "official": OFFICIAL,
        "blueprint": [{"name": d, "status": "猜想", "born": "2026-12-12",
                       "source": "nerve_forge 孤儿簇自生（未深度推理）",
                       "shadow_hits": 0, "centroid": None}
                      for d in fresh],
        "promote_rule": "shadow_hits>=5 → 深度推理：说得通＋不撞正牌 → 转正",
        "retire_rule": "蓝图连续 20 次影子零命中 → 批量清",
        "updated": time.strftime("%F %T"),
    }
    POOL.parent.mkdir(parents=True, exist_ok=True)
    POOL.write_text(json.dumps(pool, ensure_ascii=False, indent=1), "utf-8")
    print(f"两态池 ✓ 正牌 {len(OFFICIAL)} ｜ 蓝图 {len(pool['blueprint'])}"
          f"：{[b['name'] for b in pool['blueprint']]}")


if __name__ == "__main__":
    main()
