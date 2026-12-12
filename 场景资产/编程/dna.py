r"""dna.py —— 脚本基因转录器（DNA 思维执行件）

三种用法：
  python dna.py <脚本.py>      读脚本头 #DNA: S3+G2+NAV → 转录行为清单
  python dna.py --where "现状"  向量检索标志 → 命中组合＝当前坐标
  python dna.py --list          全部标志一览
基因即资产：脚本只写标志码，验收/坑/下一步从标志库转录，注意力零重算。
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent          # 场景资产/编程
ROOT = HERE.parent.parent                        # 包根（hippo1 在此）
# 标志表两级（12-12 资产分家）：自己的 beacons.json 优先，
# 缺位回落随包示例（仅九站壳，经验律不随包）
_b = next((p for p in (HERE / 'beacons.json',
             HERE / 'beacons.sample.json') if p.is_file()), None)
BEACONS = json.loads(_b.read_text("utf-8")) if _b else {}
CARDS = json.loads((HERE / "九站站卡.json").read_text("utf-8")) \
    if (HERE / "九站站卡.json").is_file() else {}


def transcript(codes: list) -> None:
    """转录：把标志码展开成完整行为上下文。"""
    for c in codes:
        b = BEACONS.get(c)
        if not b:
            print(f"  ✗ {c}: 无此标志（--list 查在册码）")
            continue
        print(f"\n◆ [{c}] {b['name']} —— 锚：{b['anchor']}")
        print(f"  全文地址：{b['addr']}")
        if c in CARDS:
            print(f"  站卡：{CARDS[c][:200]}")
        elif c.startswith("G"):
            doc = ROOT / "10_聚合发布" / "佳佳的海马体插件" / "场景资产" \
                / "编程" / "开发者记忆与经验.md"
            if doc.is_file():
                t = doc.read_text("utf-8")
                i = t.find(f"总纲{c[1]}")
                seg = t[i:i + 160].split("\n\n")[0] if i >= 0 else ""
                if seg:
                    print(f"  律文：{seg[:180]}")


def where(query: str) -> None:
    """坐标自组：查询与标志表纯锚句算相似 → 命中组合＝当前位置编码。
    （12-12 实测修正：仓文本带【标志:xx】前缀编码后被稀释甚至倒挂
    cos=-0.26——标志表 beacons.json 才是权威，向量只配纯锚句）"""
    sys.path.insert(0, str(ROOT / "02_内核"))
    sys.path.insert(0, str(ROOT))          # 包态：hippo1 直接在包根
    from hippo1 import BuiltinSemEncoder
    from hippo1.encoder import cosine
    SEM = BuiltinSemEncoder()
    qv = SEM.encode(query)
    hits = sorted(((cosine(qv, SEM.encode(b["anchor"])), c)
                   for c, b in BEACONS.items()), reverse=True)
    top = [(s, c) for s, c in hits if s > 0.30][:4]
    print(f"现状：{query}")
    if top:
        print("坐标：" + " + ".join(c for _, c in top))
        for s, c in top:
            print(f"  [{s:.3f}] {c} {BEACONS[c]['name']}")
        transcript([c for _, c in top])
    else:
        print("坐标：未命中（查表词面距离远，embedding 恢复后启用）")


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] == "--list":
        for k, b in BEACONS.items():
            print(f"  {k:<4} {b['name']:<6} {b['anchor']}")
    elif sys.argv[1] == "--where":
        where(" ".join(sys.argv[2:]))
    else:
        src = Path(sys.argv[1]).read_text("utf-8", errors="ignore")
        m = re.search(r"^#\s*DNA:\s*([\w+\-]+)", src, re.M)
        if not m:
            print("该脚本无 #DNA: 基因行（写法：#DNA: S3+G2+NAV）")
        else:
            print(f"基因：{m.group(1)} → 转录：")
            transcript(m.group(1).split("+"))
