r"""make_demo.py —— 演示仓＋仪表盘预生成（哥哥产品化令：打开包就看见）

产出 演示/ 目录：demo_生.json demo_整.json（合成样例真入仓真过闸）
＋ 仪表盘.html（view 活视图，双击即开）。setup.py 每次注册自动重刷。
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent          # 包根
sys.path.insert(0, str(HERE))
from hippo1 import BuiltinSemEncoder, NGramEncoder, Registry  # noqa
from hippo1.view import store_html  # noqa
from hippo1.vector_store import VectorStore  # noqa
from dataclasses import replace  # noqa

DEMO = HERE / "演示"
DEMO.mkdir(exist_ok=True)

# 轴：用包内注册表（18 通用轴）
reg = Registry.load(str(HERE / "06_通用尺" / "注册表_定稿.json"),
                    enc=NGramEncoder())
axes = [replace(e.to_spec(), origin=None, anchor_fp=None,
                encoder_fp=None, radius=0.722)
        for e in reg.entries.values() if e.role == "axis"]
NGR, SEM = NGramEncoder(), BuiltinSemEncoder()

# 合成样例（无隐私：绕话日记＋事务记忆＋文学画像示范）
SAMPLES = [
    ("王伯说他看见小妹从阳台跑过，应该是小妹碰倒的花盆。",
     "传闻", "演示日记@1"),
    ("后来听清楚了：花盆其实是猫跳上去蹬下来的，谁都没碰。",
     "已应用", "演示日记@2"),
    ("钥匙以为丢在地铁上，翻包才发现是我自己放进了冰箱。",
     "已应用", "演示日记@3"),
    ("妈妈对周末去外婆家的事，没说她同意。",
     "发言", "演示日记@4"),
    ("补记：那句『以后别用力摔』其实是爸爸的原话，师傅只是照搬。",
     "已应用", "演示日记@5"),
    ("整理纪律：全员红灯先怀疑尺，再怀疑物。",
     "已应用", "工作记忆@6"),
    ("导出机制：执行即导出，引擎缺席诚实标未裁。",
     "已应用", "工作记忆@7"),
    ("场景分区：文学读数进记忆账必须带双地址。",
     "已应用", "工作记忆@8"),
    ("那句『算了』像块冰滑进胃里——借物写人的痛感。",
     "发言", "文学示范@9"),
    ("查清楚是谁弄倒的，靠的不是记忆容量是坐标回访。",
     "已应用", "工作记忆@10"),
]

for junk in (DEMO / "demo_生.json", DEMO / "demo_整.json"):
    junk.unlink(missing_ok=True)
vs = VectorStore(DEMO / "demo_生.json", DEMO / "demo_整.json",
                 NGR, SEM, specs=axes)
for text, reality, src in SAMPLES:
    vs.admit(text, {"reality": reality, "source": src,
                    "cov": SEM.coverage(text)})
r = vs.promote_all()
vs.sleep(50)
vs.save()
print(f"演示仓：入 {len(SAMPLES)} · 升 {r['promoted']} · 拦由 {r['拦由']}")

# 仪表盘
out = DEMO / "仪表盘.html"
store_html(DEMO / "demo_整.json", out,
           axis_ids=[a.id for a in axes[:8]])
print(f"仪表盘: {out.name} {out.stat().st_size // 1024}KB ✓（双击即开）")
