r"""tpl_check.py —— 独立纪律检查器（不信自报，regex＋ast 机检）

用法：python tpl_check.py 脚本.py [脚本2.py ...]
输出：语法层＋14 条纪律覆盖打分，json 落盘可对比。
one_shot 是反向纪律：出现 while True 且无 sleep 上限/退出＝违例点名。
"""
import ast
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
# 纪律库两级（12-12 资产分家）：接入方自己的 disciplines.json 优先
# （样本\ 或 场景资产\编程\），缺位回落随包通用模板——随包的是壳，
# 不是任何人的私有经验
_own = next((p for p in (HERE / "disciplines.json",
             HERE.parent / "场景资产" / "编程" / "disciplines.json")
             if p.is_file()), None)
_ds = _own or HERE.parent / "场景资产" / "编程" / "disciplines.template.json"
DS = json.loads(_ds.read_text("utf-8"))["disciplines"]


def check(path):
    src = Path(path).read_text("utf-8", errors="replace")
    try:
        ast.parse(src)
        syntax = "过"
    except SyntaxError as e:
        syntax = f"炸 L{e.lineno}"
    hit = []
    miss = []
    for d in DS:
        if d["id"] == "one_shot":           # 反向断言单独判
            bad = bool(re.search(r"while\s+True", src)) and not re.search(
                r"(break|return|sys\.exit|poll\(\))", src)
            (miss if bad else hit).append("one_shot")
            continue
        if re.search(d["assert"], src, re.M):
            hit.append(d["id"])
        else:
            miss.append(d["id"])
    return {"file": str(path), "syntax": syntax,
            "covered": len(hit), "total": len(DS) - 1,
            "hit": hit, "miss": miss,
            "score": round(len(hit) / (len(DS) - 1) * 100)}


if __name__ == "__main__":
    rows = [check(x) for x in sys.argv[1:]]
    for r in rows:
        print(f"{r['file']}: 语法{r['syntax']} "
              f"纪律 {r['covered']}/{r['total']}（{r['score']}分）"
              f" 缺:{r['miss'] or '无'}")
    out = HERE / "判据_模板机检.json"
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("→", out.name)
