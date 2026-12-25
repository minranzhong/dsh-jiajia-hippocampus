r"""folder_guard.py —— 落盘守门件（第二十八层·防无限递归建夹）

生成资产入夹是纪律，但"自动建夹"本身能闯祸：按内容套娃
（a/b/c/…）、符号链接环、脚本发疯——目录树能长到文件系统
报错。本件是所有**生成类落盘**的统一闸口：

    from hippo1.folder_guard import ensure_dir, safe_write

    ensure_dir(root / "判据" / "牌层")      # 建夹，深度闸把关
    safe_write(root / "报告" / "x.md", 文本)  # 建夹＋原子写

硬规矩（超了显式炸，绝不静默截断或悄悄少建）：
  ① 深度闸：目标相对 root 的层数 ≤ MAX_DEPTH（默认 20，
     项目约定（12-12）"不超过 20 层省得无限递归"）；
  ② 越界闸：目标必须在 root 之内（防 .. 逃逸与绝对路径混入）；
  ③ 符号链接环探测：沿途任何 symlink 指回祖先即拒；
  ④ 原子写：先 .tmp 再 os.replace（中断不毁档）。
"""
from __future__ import annotations

import os
from pathlib import Path

MAX_DEPTH = 20


def _no_symlink_loop(p: Path, root: Path) -> None:
    """自 root 向下逐段走，任何一段是符号链接且解析后落在
    已访问集合（＝指回祖先/横向环）即拒。p 已是 resolve 后路径。"""
    seen: set[str] = {str(root)}
    cur = root
    try:
        rel_parts = p.relative_to(root).parts
    except ValueError as e:
        raise ValueError(f"越界：{p} 不在 {root} 之内") from e
    for part in rel_parts:
        cur = cur / part
        if cur.is_symlink():
            tgt = str(cur.resolve())
            if tgt in seen:
                raise ValueError(f"符号链接环：{cur} → {tgt}")
            seen.add(tgt)


def ensure_dir(path: str | Path, root: str | Path,
               max_depth: int = MAX_DEPTH) -> Path:
    """建目录（parents）＋深度/越界/环三重闸。返回 Path。

    先 resolve 再验（12-12 实测抓出的真 bug：Path 构造会把
    root/../outside 自动归一化，不 resolve 越界闸形同虚设；
    且必须在任何 mkdir 之前完成全部校验）。"""
    r = Path(root).resolve()
    p = Path(path).resolve()
    try:
        rel = p.relative_to(r)
    except ValueError as e:
        raise ValueError(f"越界：{path} 解析后不在 {r} 之内，拒绝建夹") \
            from e
    depth = len(rel.parts)
    if depth > max_depth:
        raise ValueError(
            f"深度闸：{rel} 距根 {depth} 层 > 上限 {max_depth}——"
            f"疑似套娃建夹，先想清楚目录结构再落盘")
    _no_symlink_loop(p, r)
    p.mkdir(parents=True, exist_ok=True)
    return p


def safe_write(path: str | Path, text: str, root: str | Path,
               max_depth: int = MAX_DEPTH) -> Path:
    """生成类落盘唯一姿势：过闸建夹 → .tmp → 原子 replace。"""
    p = Path(path)
    ensure_dir(p.parent, root, max_depth)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(text, "utf-8")
    os.replace(tmp, p)
    return p
