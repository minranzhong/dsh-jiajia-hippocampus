import sys
import tempfile
from pathlib import Path

# 内核定位：本件在 样本\，包根即内核父目录（陌生环境自适应）
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from hippo1.folder_guard import ensure_dir, safe_write  # noqa

root = Path(tempfile.mkdtemp(prefix="fg_test_"))
ok = fail = 0

def case(name, fn, should_raise):
    global ok, fail
    try:
        fn()
        if should_raise:
            fail += 1
            print(f"✗ {name}: 该炸没炸！")
        else:
            ok += 1
            print(f"✓ {name}: 正常放行")
    except ValueError as e:
        if should_raise:
            ok += 1
            print(f"✓ {name}: 正确拒绝 → {str(e)[:60]}")
        else:
            fail += 1
            print(f"✗ {name}: 误杀 → {e}")

# ① 深度闸：20 层放行、21 层拒
deep20 = root.joinpath(*[f"d{i}" for i in range(20)])
case("20 层（上限内）", lambda: ensure_dir(deep20, root), False)
deep21 = root.joinpath(*[f"e{i}" for i in range(21)])
case("21 层（超上限）", lambda: ensure_dir(deep21, root), True)

# ② 越界闸：root 外路径拒
case("越界逃逸 ../", lambda: ensure_dir(root / ".." / "outside",
                                        root), True)
case("root 外兄弟路径", lambda: ensure_dir(root.parent / "sib_x",
                                          root), True)

# ③ 符号链接环（无权限建 symlink 时跳过并说明）
import os
try:
    a = root / "loopA"
    a.mkdir()
    os.symlink(str(a), str(a / "back"))
    case("symlink 指回祖先", lambda: ensure_dir(a / "back" / "x" / "y",
                                                root), True)
except OSError as e:
    print(f"⊘ symlink 测试跳过（本机权限）：{type(e).__name__}")

# ④ safe_write 正路：建夹＋原子写＋不留 tmp
p = safe_write(root / "判据" / "牌层" / "x.json", '{"a":1}', root)
good = p.is_file() and p.read_text("utf-8") == '{"a":1}' \
    and not (root / "判据" / "牌层" / "x.json.tmp").exists()
print(("✓" if good else "✗"), "safe_write 建夹+原子写+tmp 清账")
ok += good
fail += not good

# ⑤ 幂等：重复建同目录不炸
ensure_dir(root / "判据" / "牌层", root)
ensure_dir(root / "判据" / "牌层", root)
print("✓ 幂等重入不炸")

print(f"\n合计：过 {ok} · 败 {fail}")
import shutil
shutil.rmtree(root, ignore_errors=True)
sys.exit(1 if fail else 0)
