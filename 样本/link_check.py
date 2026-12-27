"""链接体检：README/CONTRIBUTING/总说明书/说明书文件夹内所有相对链接与
反引号路径引用是否指向实存文件。死链逐条点名，不静默。"""
import re
import sys
from pathlib import Path

repo = Path(__file__).resolve().parent.parent   # 本件住 样本\，仓根＝上一级
dead = 0
docs = ["README.md", "CONTRIBUTING.md", "1.0版本说明书.md", "说明书/附属引擎说明书.md"]
if (repo / "说明书" / "README.md").is_file():
    docs.append("说明书/README.md")
for rel in docs:
    f = repo / rel
    if not f.is_file():
        print(f"✗ 文档本体缺失: {rel}")
        dead += 1
        continue
    t = f.read_text("utf-8", errors="ignore")
    # markdown 链接 (xxx) 与 反引号路径（含分隔符且以扩展名结尾）
    # 书名号不作链接检——中文文档里《命令片段》大量存在，误报淹没真死链
    targets = set(re.findall(r'\]\(([^)#?\s]+\.(?:md|py|json|html))\)', t))
    targets |= {s for s in re.findall(r'`([^`\s]*[/\\][^`\s]*\.(?:md|py|json|html))`', t)}
    for tg in sorted(targets):
        tg2 = tg.replace("\\", "/").strip("`")
        if tg2.startswith(("http", "www.")):
            continue
        cand = [repo / tg2, repo / "说明书" / tg2,
                repo / "场景资产" / "文学" / tg2,
                repo / "设计文档" / tg2, repo / "演示" / tg2,
                repo / "样本" / tg2, repo / "hippo1" / tg2]
        if not any(p.is_file() for p in cand):
            print(f"⚠ {rel} → 「{tg}」 未命中实存文件")
            dead += 1
print("死链数:", dead, "🟢" if dead == 0 else "🔴 逐条核对上表")
sys.exit(1 if dead else 0)
