r"""gen_folder_readme.py —— 文件夹说明书生成器（跑即生成，幂等）

每个文件夹的 README 由两部分组成：
① 用途宣言（生成器内置映射，稳定文案）
② 文件清单（实时扫描：.py 取 docstring 首行、.md 取首个标题、
   .json 取 schema/desc 字段）——永不手改，重跑即刷新。
用法：python gen_folder_readme.py   （setup.py 末段自动跑）
"""
import json
import re
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent

PURPOSE = {
    "06_通用尺": "通用尺注册表所在——18 把冻结轴的身份账本（fp/锚集/"
               "半径/户口四要素）。改动此目录＝动坐标层，须主人重冻。",
    "hippo1": "内核包（27 层全在此）：坐标读数/仓与闸/整理管线/壳酶/"
              "双层引擎/三管理器/神经信号。层→文件对照见包根《README.md》"
              "层地图与《1.0版本说明书.md》各节。",
    "场景资产": "场景尺组与工具：文学（10 把尺+243 词库+暗层探测）、"
              "编程（九站流程轴+基因转录器+经验牌壳模板）。"
              "各子目录有自带 README；真实经验数据不随包（资产分家）。",
    "设计文档": "设计文档副本（生物原理翻译清单、坐标系统蓝图等）——"
              "读实现之前先读这里，理解每层'在分清楚什么'。",
    "演示": "开箱可见的演示区：demo 生/整仓（10 条样例真数据）＋"
           "仪表盘.html（双击即开，零服务）＋仓视图。make_demo.py 重刷。",
    "样本": r"编程模板与机检器：T1/T2/T4 模板（出生自带 #ZONE 户口）、"
           r"tpl_check.py 纪律机检（自己的 disciplines.json 优先，"
           r"缺位回落场景资产\编程\disciplines.template.json）。",
}


def describe(f: Path) -> str:
    try:
        if f.suffix == ".py":
            t = f.read_text("utf-8", errors="ignore")[:800]
            m = re.search(r'(?:r?"""|r?\'\'\')\s*\n?\s*([^\n"\'）]{6,80})',
                          t)
            if not m:
                m = re.search(r"^#\s*(.+)$", t, re.M)
            return (m.group(1).strip() if m else "（无 docstring）")[:70]
        if f.suffix == ".md":
            for ln in f.read_text("utf-8", errors="ignore"
                                  ).splitlines()[:10]:
                if ln.strip().startswith("#"):
                    return ln.strip().lstrip("# ").strip()[:70]
            return "（无标题行）"
        if f.suffix == ".json":
            d = json.loads(f.read_text("utf-8", errors="ignore")[:4000])
            if isinstance(d, dict):
                for k in ("schema", "desc", "description", "note"):
                    if k in d:
                        return str(d[k])[:70]
                return f"顶层键 {len(d)} 个"
            return "列表数据"
    except Exception:
        return "（读取失败）"
    return f"（{f.suffix} 数据文件）"


def main() -> int:
    made = 0
    for dname, purpose in PURPOSE.items():
        d = HERE / dname
        if not d.is_dir():
            continue
        rows = []
        for f in sorted(d.iterdir()):
            if f.name == "README.md" or f.name == "__pycache__":
                continue
            if f.is_dir():
                sub = len(list(f.rglob("*")))
                rows.append(f"| `{f.name}/` | 子目录（{sub} 项） |")
            else:
                rows.append(f"| `{f.name}` | {describe(f)} |")
        body = (f"# {dname}\n\n{purpose}\n\n"
                f"## 文件清单（自动生成本段，重跑 gen_folder_readme 刷新）\n\n"
                f"| 文件 | 说明 |\n|---|---|\n" + "\n".join(rows) +
                "\n\n<!-- 清单段自动生成，勿手改；重跑 gen_folder_readme 刷新 -->\n")
        (d / "README.md").write_text(body, "utf-8")
        made += 1
    print(f"文件夹 README 生成：{made} 个目录 ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
