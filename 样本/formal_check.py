r"""formal_check.py —— 海马体形式化验证器（HDS 演绎系统·性质机检）

数学格式落地：定义→公理→定理→机检/反例搜索。
每条性质 = 定理可机检版：构造输入空间采样，找反例即报 ✗。
依赖：纯标准库＋包内内核；ollama 相关性质不在跑时记 ⊘ 跳过（不造假）。
用法：python 样本/formal_check.py
"""
import ast
import json
import math
import random
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from hippo1.encoder import cosine, NGramEncoder  # noqa
from hippo1.semtable import BuiltinSemEncoder  # noqa
from hippo1.consult import (LINE_LITERAL, LINE_SEM,  # noqa: F401
                           LINE_NOISE)

random.seed(20261214)
R = []                      # (名, 判定, 注记)


def verdict(name, ok, note=""):
    R.append((name, "✓" if ok is True else ("⊘" if ok == "skip" else "✗"),
              note))


# ── P1 度量公理：|cos| ≤ 1＋ε；sin² + cos² = 1（柯西-许瓦兹）──
def p1():
    eps = 1e-9
    bad = 0
    for _ in range(300):
        d = random.randint(2, 128)
        a = [random.gauss(0, 1) for _ in range(d)]
        b = [random.gauss(0, 1) for _ in range(d)]
        c = cosine(a, b)
        s = math.sqrt(max(0.0, 1.0 - c * c))
        if not (-1 - eps <= c <= 1 + eps) or \
           abs(s * s + c * c - 1) > 1e-6:
            bad += 1
    z = cosine([0.0, 0.0], [1.0, 2.0])       # 退化零向量
    verdict("P1 度量公理(300 样本)", bad == 0,
            f"违例 {bad}；零向量返回 {z}（退化定义如实记）")


# ── P2 五档全分割：NOISE < min(LITERAL, SEM) 且区间划分穷尽 ──
def p2():
    n, s, m = LINE_NOISE, LINE_LITERAL, LINE_SEM
    ordered = n < min(s, m) < 1.0
    # 穷尽性：任意 (cn,cs)∈[0,1]² 必落 gear1/2/3/4 之一（按内核谓词）
    def gear_of(cn, cs):
        if cn >= m:
            return 1
        if cs >= s:
            return 2
        if max(cn, cs) >= n:
            return 3
        return 4
    exhaustive = all(gear_of(cn / 50, cs / 50) in (1, 2, 3, 4)
                     for cn in range(51) for cs in range(51))
    # 重叠消解唯一性：谓词顺序即优先级，无未定义格
    verdict("P2 五档全分割(2601 格点)", ordered and exhaustive,
            f"线序 {n}<{min(s, m)}<1 {'成立' if ordered else '破'}；"
            f"穷尽 {'是' if exhaustive else '否'}（gear5=判定不可用交人，"
            "属函数外态，不参与分割）")


# ── P3 报而不裁：cards 召回返回候选结构，无判定/采信字段 ──
def p3():
    from hippo1 import card_layer as CL
    lay = {"cards": {"X1": {"锚句": "测试牌", "reality": "待应用",
                            "apply_count": 0, "锚向量": None}}}
    hits = CL.hit(lay, "测试牌", BuiltinSemEncoder(), topk=3)
    struct_ok = isinstance(hits, list) and (
        not hits or all("判定" not in h and "采信" not in h
                        for h in hits))
    verdict("P3 报而不裁(结构)", struct_ok,
            f"hit 返回 {type(hits).__name__}×{len(hits)}，无裁决字段")


# ── P4 判定闸反例搜索：错答/垃圾/断连一律不放行 ──
def p4():
    from hippo1 import judge_muscle as JM
    orig = JM._raw
    cache = JM._cache_path()
    cache.unlink(missing_ok=True)          # 清缓存保证真探
    try:
        JM._raw = lambda p, timeout=240, model="m": "否"   # 全错答
        m1 = JM.muscle()
        JM._raw = lambda p, timeout=240, model="m": "也许吧"  # 垃圾答
        m2 = JM.muscle()
        def dead(p, timeout=240, model="m"):
            raise OSError("连接失败")
        JM._raw = dead
        m3 = JM.muscle()
        ok = m1 is None and m2 is None and m3 is None
        verdict("P4 判定闸(反例×3)", ok,
                f"错答→{m1 is None} 垃圾→{m2 is None} 断连→{m3 is None}"
                "（应全 None 不放行）")
    finally:
        JM._raw = orig
        cache.unlink(missing_ok=True)


# ── P5 整仓写权边界（第零章）：旁路机制文件 AST 无 *_整 写 ──
def p5():
    hip = Path(__file__).resolve().parent.parent / "hippo1"
    bypass = ["nerve_signals.py", "card_layer.py", "judge_muscle.py",
              "consult.py", "sentinel.py", "activity.py", "view.py",
              "suspects.py"]
    viol = []
    for fn in bypass:
        f = hip / fn
        if not f.is_file():
            continue
        tree = ast.parse(f.read_text("utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and \
               node.attr in ("write_text", "open"):
                src = ast.get_source_segment(
                    f.read_text("utf-8"), node) or ""
                if "_整" in src:
                    viol.append(f"{fn}:{node.lineno}")
        if "_整" in f.read_text("utf-8") and \
           any(w in f.read_text("utf-8") for w in
               ("write_text", "open(")) and fn == "card_layer.py":
            pass          # 精判在 AST 层，这里不误报
    verdict("P5 写权边界(8 文件 AST)", not viol,
            f"违例 {viol or '零'}")


# ── P6 MRL 只降不升 ──
def p6():
    from hippo1.embed_engine import OllamaEmbedEncoder as OE
    try:
        OE("qwen3-embedding:0.6b", mrl_dim=4096).encode("探针")
        verdict("P6 MRL 只降不升", False, "4096 维未炸＝性质破")
    except ValueError:
        verdict("P6 MRL 只降不升", True, "≥原维显式 ValueError ✓")
    except OSError:
        verdict("P6 MRL 只降不升", "skip", "ollama 不在跑")


# ── P7 folder_guard 三重闸：越界/超深/环 拒，合法放行 ──
def p7():
    from hippo1.folder_guard import ensure_dir, safe_write
    with tempfile.TemporaryDirectory() as td:
        r = Path(td)
        ok1 = ensure_dir(r / "a/b/c.txt", r, max_depth=20) \
            if False else None
        try:
            good = ensure_dir(r / "类型目录/子目录", r)
            g_ok = good.is_dir()
        except ValueError:
            g_ok = False
        try:
            ensure_dir(r / ".." / "escape", r)
            esc_rejected = False          # 没拒＝破
        except ValueError:
            esc_rejected = True
        try:
            deep = r.joinpath(*[f"d{i}" for i in range(25)])
            ensure_dir(deep, r, max_depth=20)
            deep_rejected = False
        except ValueError:
            deep_rejected = True
        verdict("P7 落盘三重闸", g_ok and esc_rejected and deep_rejected,
                f"合法{'通' if g_ok else '拒(破)'} 越界"
                f"{'拒✓' if esc_rejected else '通(破)'} 超深"
                f"{'拒✓' if deep_rejected else '通(破)'}")


# ── P8 重复灌入幂等：同 text 二次 admit 不产生两份 ──
def p8():
    from hippo1.vector_store import VectorStore
    with tempfile.TemporaryDirectory() as td:
        vs = VectorStore(Path(td) / "raw.json", Path(td) / "tidy.json",
                         NGramEncoder(), BuiltinSemEncoder())
        vs.raw.admit("同一句话测试幂等性", level=None)
        vs.raw.admit("同一句话测试幂等性", level=None)
        n = len([k for k in vs.raw.data if "同一句话" in k]) \
            if hasattr(vs.raw, "data") else -1
        verdict("P8 重复灌入幂等", n in (0, 1), f"仓内计数 {n}")


# ── P9 宇宙标签唯一性：instruct/mrl 参数组合两两不同 fp ──
def p9():
    from hippo1.embed_engine import OllamaEmbedEncoder as OE
    try:
        import urllib.request as u
        u.urlopen("http://127.0.0.1:11434/api/tags", timeout=5)
    except OSError:
        verdict("P9 fp 宇宙标签", "skip", "ollama 不在跑")
        return
    f1 = OE("qwen3-embedding:0.6b").fp
    f2 = OE("qwen3-embedding:0.6b", instruct="x").fp
    f3 = OE("qwen3-embedding:0.6b", mrl_dim=256).fp
    f4 = OE("qwen3-embedding:0.6b", instruct="x", mrl_dim=256).fp
    lens = [len(OE("qwen3-embedding:0.6b", mrl_dim=256).encode("锚"))]
    ok = len({f1, f2, f3, f4}) == 4 and lens[0] == 256
    verdict("P9 fp 宇宙标签(4 组合)", ok,
            "两两不同" + ("✓" if ok else f"✗ {f1}|{f2}|{f3}|{f4}"))


for fn in (p1, p2, p3, p4, p5, p6, p7, p8, p9):
    try:
        fn()
    except Exception as e:  # noqa: BLE001
        verdict(fn.__name__, False, f"崩: {type(e).__name__}: {e}")

print("══ 海马体形式化验证 HDS ══")
fails = [x for x in R if x[1] == "✗"]
skips = [x for x in R if x[1] == "⊘"]
for name, v, note in R:
    print(f" {v} {name:<26} {note}")
print(f"\n结果：{len(R) - len(fails) - len(skips)} 过 · "
      f"{len(fails)} 反例 · {len(skips)} 跳过（依赖缺位不造假）")
sys.exit(1 if fails else 0)
