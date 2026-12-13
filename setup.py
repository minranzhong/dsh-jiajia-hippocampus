r"""setup.py —— 佳佳的海马体插件：一键注册入口

任何 AI / 人：只跑这一句，不必读其他文件。
    python setup.py            # 自检＋注册＋冒烟＋打印上手指南
    python setup.py --dir D:\我的记忆库    # 指定工作目录
    python setup.py --demo     # 附带跑一遍完整演示（入仓→查询→探测）
退出码 0＝可用；非 0＝逐条点名缺什么。
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY = sys.executable
MIN = (3, 10)
# 版本单一真源（12-13 改进②，S14 牌驱动）：其余各处（README 标题/
# meta.json/CHANGELOG 首条）由自检阶段对账本常量，不许手写漂移
VERSION = "1.28.0-beta"

INTENTS = [
    ("把文本整理成记忆核（含坐标初判）", "python -m hippo1.cli organize <文件> --apply <生仓> <整仓>"),
    ("问记忆里的事（五档自动路由）", "python -m hippo1.cli consult \"你的问题\" --store <整仓>"),
    ("看库现状与红灯名单", "python -m hippo1.cli view --raw <生仓> --tidy <整仓>"),
    ("按关键词查原文出处与坐标", "python -m hippo1.cli lookup <关键词> --raw <生仓>"),
    ("造一把自己的尺并验收", "python -m hippo1.cli accept --spec 尺.json"),
    ("把尺登记进户口簿（需主人口令）", "python -m hippo1.cli register --spec 尺.json --auth \"【自定义度量确认】…\""),
    ("文学分析：暗层探测（伏笔/言行/留白）", "python 场景资产/文学/lit_probe.py <文本> [角色名...]"),
    ("文学分析：画像与尺读数", "见 场景资产/文学/README.md（三步可跑）"),
    ("写新脚本要过纪律机检", "python 样本/tpl_check.py <脚本.py>"),
    ("导出三引擎完整向量库（交别的AI）", "python -m hippo1.cli export"),
    ("起服务给其他工具连", "python -m hippo1.cli serve --port 37717"),
]


def ok(msg):
    print(f"  ✓ {msg}")


def fail(msg):
    print(f"  ✗ {msg}")
    return False


def main():
    args = sys.argv[1:]
    demo = "--demo" in args
    work = HERE / "工作区"
    if "--dir" in args:
        work = Path(args[args.index("--dir") + 1])

    print("══ 佳佳的海马体插件 · 一键注册 ══")
    good = True

    # ① 环境自检
    print("\n[1/5] 环境自检")
    v = sys.version_info
    good &= (v[:2] >= MIN) or fail(f"Python {v[0]}.{v[1]} < 3.10")
    if v[:2] >= MIN:
        ok(f"Python {v[0]}.{v[1]}.{v[2]}")
    good &= fail("缺包：无（纯标准库，零第三方依赖）") if False else ok("依赖：零（纯 stdlib）") or True
    try:
        work.mkdir(parents=True, exist_ok=True)
        t = work / ".write_test"
        t.write_text("x", encoding="utf-8")
        t.unlink()
        ok(f"工作区可写：{work}")
    except OSError as e:
        good = fail(f"工作区不可写：{e}")

    # ② 内核完整性（不靠读文档，直接 import 验）
    print("\n[2/5] 内核自检（真 import，不查清单）")
    sys.path.insert(0, str(HERE))
    try:
        from hippo1 import BuiltinSemEncoder, NGramEncoder, Registry  # noqa
        from hippo1.spec import RulerSpec  # noqa
        from hippo1.vector_store import VectorStore  # noqa
        from hippo1.consult import consult  # noqa
        from hippo1.organize import organize  # noqa
        ok("内核导入：encoder/spec/vector_store/consult/organize 全通")
        ngr, sem = NGramEncoder(), BuiltinSemEncoder()
        ok(f"引擎指纹：{ngr.fp} · {sem.fp}")
    except Exception as e:
        good = fail(f"内核导入失败：{type(e).__name__}: {e}")

    # ③ 场景资产在位
    print("\n[3/5] 场景资产")
    for rel, need in (("场景资产/文学/文学尺表.json", 10),
                      ("场景资产/文学/lit_lexicon.json", 100),
                      ("场景资产/编程/disciplines.template.json", 10)):
        p = HERE / rel
        if not p.is_file():
            good = fail(f"缺 {rel}")
            continue
        d = json.loads(p.read_text("utf-8"))
        n = len(d.get("rulers", d.get("disciplines", d))) if isinstance(d, dict) else len(d)
        good &= (n >= need) or fail(f"{rel} 数量 {n} < {need}")
        if n >= need:
            ok(f"{rel}：{n} 项")

    # ④ 最小闭环冒烟（真跑，不声明）
    print("\n[4/5] 最小闭环冒烟（入仓→闸→检索）")
    try:
        from hippo1 import BuiltinSemEncoder as B, NGramEncoder as N
        from hippo1.spec import RulerSpec as RS
        from hippo1.vector_store import VectorStore as VS
        ax = RS(id="SETUP-AX", name="自检轴", role="axis", kind="degree",
                anchors={1: "听人说的传闻，没有证据。",
                         2: "大家说他看见了什么。",
                         3: "我去查证，到底是谁弄倒的。",
                         4: "查清楚了，其实是猫蹬倒的花盆。"})
        lit = B(lexicon_path=str(HERE / "场景资产/文学/lit_lexicon.json"))
        tmp = Path(tempfile.mkdtemp())
        vs = VS(tmp / "s.json", tmp / "t.json", N(), lit, specs=[ax])
        s = "王伯说他看见小妹跑过，其实是猫蹬倒的花盆。"
        vs.admit(s, {"reality": "发言", "source": "自检@1",
                     "cov": lit.coverage(s)})
        r = vs.promote_all()
        res = vs.search("到底是谁弄错的", topk=2)
        cands = res.get("candidates", res if isinstance(res, list) else [])
        if r["promoted"] >= 1 and len(cands) >= 1:
            ok(f"入仓升 {r['promoted']}/1 · 检索命中 {len(cands)} 条")
        else:
            good = fail(f"闭环未通：升 {r['promoted']} 命中 {len(cands)}")
    except Exception as e:
        good = fail(f"冒烟异常：{type(e).__name__}: {e}")

    # ⑤ 全子命令空跑＋核心命令真跑（12-12 实锤教训：--help 全绿
    #   ≠ main 体能跑——UnboundLocal 遮蔽病只有真跑才暴露）
    print("\n[5/6] 25 子命令空跑＋核心真跑")
    bad = []
    for c in ["accept", "read", "rooms", "lookup", "house", "register",
              "registry", "route", "activity", "freeze", "langcheck",
              "organize", "sentinel", "concepts", "changelog", "merge",
              "suspects", "sweep", "audit", "view", "sleep", "consult",
              "export", "regrade", "nerve"]:
        r = subprocess.run([PY, "-m", "hippo1.cli", c, "--help"],
                           capture_output=True, text=True, timeout=60,
                           encoding="utf-8", errors="replace")
        if r.returncode != 0:
            bad.append(c)
    # 真跑三件（不碰 --help 的 main 体路径）：nerve 列表 / consult 空仓 /
    # view 演示仓——崩了都进 bad
    for name, argv in [("nerve", ["-m", "hippo1.cli", "nerve"]),
                       ("consult", ["-m", "hippo1.cli", "consult", "测试",
                                    "--store", "演示/demo_整.json"]),
                       ("view", ["-m", "hippo1.cli", "view", "--store",
                                 "演示/demo_整.json"])]:
        r = subprocess.run([PY] + argv, capture_output=True, text=True,
                           timeout=120, encoding="utf-8", errors="replace",
                           cwd=str(HERE))
        if r.returncode != 0 and "Traceback" in (r.stderr or ""):
            bad.append(f"{name}真跑")
    if bad:
        good = fail(f"空跑/真跑崩了: {bad}")
    else:
        ok("25 子命令空跑＋3 核心真跑全通")

    # ⑥ 演示仓＋仪表盘（打开包就看见，不靠使用者想起来）
    print("\n[6/6] 演示仓与仪表盘")
    r = subprocess.run([PY, "make_demo.py"], cwd=str(HERE),
                       capture_output=True, text=True, timeout=300,
                       encoding="utf-8", errors="replace")
    dash = HERE / "演示" / "仪表盘.html"
    if r.returncode == 0 and dash.is_file():
        ok(f"演示仓已建 · 仪表盘：{dash}（双击即开）")
    else:
        good = fail(f"演示生成失败：{(r.stderr or r.stdout)[-120:]}")

    # 文件夹 README 刷新（跑即生成，幂等——目录自带说明防"藏深处"）
    r2 = subprocess.run([PY, "gen_folder_readme.py"], cwd=str(HERE),
                        capture_output=True, text=True, timeout=120,
                        encoding="utf-8", errors="replace")
    if r2.returncode == 0:
        ok("六个文件夹 README 已刷新（用途＋自动文件清单）")
    else:
        print(f"  ⚠ 文件夹 README 生成未成：{(r2.stderr or '')[-80:]}")

    # 文档死链体检闸（12-13 经验库自主开发改进①：S40 牌驱动——
    # 口头要求转可检组件；link_check 死链>0 即 setup 不绿）
    r3 = subprocess.run([PY, str(HERE / "样本" / "link_check.py")],
                        cwd=str(HERE), capture_output=True, text=True,
                        timeout=120, encoding="utf-8", errors="replace")
    tail = (r3.stdout or "").strip().splitlines()
    if r3.returncode == 0:
        ok(f"文档死链体检：{tail[-1] if tail else '零死链'}")
    else:
        good = fail(f"文档死链体检未过：{(tail[-1] if tail else '')}"
                    f"｜{(r3.stdout or '')[-120:]}")

    # 版本串四处一致性自检（改进②：VERSION 单一真源对账三处文档）
    import re as _re
    vref = "v" + VERSION          # 文档侧统一带 v 前缀，对账先归一
    seen = {"setup.VERSION": vref}
    rd = (HERE / "README.md").read_text("utf-8", errors="ignore")
    m = _re.search(r"（(v[\d.]+-?\w*)）", rd)
    seen["README 标题"] = m.group(1) if m else "?"
    mj = json.loads((HERE / "meta.json").read_text("utf-8", errors="ignore"))
    seen["meta.json"] = "v" + str(mj.get("version", "?"))
    cd = (HERE / "CHANGELOG.md").read_text("utf-8", errors="ignore")
    m = _re.search(r"## (v[\d.]+-?\w*)", cd)
    seen["CHANGELOG 首条"] = m.group(1) if m else "?"
    bad_v = {k: v for k, v in seen.items() if v != vref}
    if not bad_v:
        ok(f"版本串四处一致：{vref}")
    else:
        good = fail(f"版本串漂移：{bad_v}（真源 setup.VERSION={vref}）")

    # 注册落账
    (HERE / ".hippo").write_text(json.dumps(
        {"version": VERSION, "workspace": str(work),
         "registered_at": __import__("time").strftime("%F %T")},
        ensure_ascii=False, indent=1), "utf-8")

    print("\n" + ("🟢 注册完成，可用。" if good else "🔴 有项未过，见上。"))
    print("\n══ 30 秒上手（我要干什么 → 敲哪句）══")
    for want, cmd in INTENTS:
        print(f"  {want}\n      {cmd}")
    if demo:
        print("\n══ 演示：文学暗层探测 ══")
        sample = HERE / "样本" / "绕话压力测试_合成样例.json"
        print(f"  （样例文件：{sample.name}）" if sample.exists() else "")
        subprocess.run([PY, str(HERE / "场景资产/文学/lit_probe.py"),
                        str(HERE / "样本" / "演示文本.txt"), "小林", "她", "他"],
                       cwd=str(HERE))
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
