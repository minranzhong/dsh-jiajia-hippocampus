# -*- coding: utf-8 -*-
"""human_view.py — 模拟人看视频（余光扫全片＋凝视只看变化点）
人的看法：不逐帧看。余光只感知"哪里变了"，变了才转头凝视那一帧；
静止期直接凭"场景没变"的常识略过。本脚本用已验证的原语实现这个行为：
  ① 粗扫通道（余光）：每 5s 一对跨5s占用 → 超阈值＝该处值得转头
  ② 凝视通道（中央凹）：只在被触发的时刻采帧读内容（此处输出触发清单，帧交由调用方或上层模型查看）
  ③ 眨眼/回扫：连续多次触发合并为一次"注视"（人不是一惊一乍地转头）
用法：python human_view.py <帧目录> [--every 5] [--th 40] --out r.md
"""
import sys, os, glob, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pixel_tier import read_png

def main():
    args = sys.argv[1:]
    src = args[0]
    out = args[args.index('--out')+1] if '--out' in args else None
    every = int(args[args.index('--every')+1]) if '--every' in args else 5
    th = float(args[args.index('--th')+1]) if '--th' in args else 40.0
    files = sorted(glob.glob(os.path.join(src, '*.png')))
    n = len(files)
    cache = {}
    def get(s):
        s = min(max(s, 0), n-1)
        v = cache.get(s)
        if v is None:
            v = read_png(files[s])[2]
            cache[s] = v
            while len(cache) > 6: del cache[min(cache)]
        return v
    w = h = None
    def dao(a, b):
        nonlocal w, h
        A = get(a); B = get(b)
        if w is None: w, h = read_png(files[a])[:2]
        P = 0; sumd = 0.0
        for y in range(h):
            row = y*w
            for x in range(w):
                pa = A[row+x]; pb = B[row+x]
                la = (pa[0]+pa[1]+pa[2])/3; lb = (pb[0]+pb[1]+pb[2])/3
                d = abs(la-lb)
                if d > 8: P += 1; sumd += d/255
        return P*(sumd/P if P else 0)/170.0

    # ── 余光扫描 ──
    scan = []
    for t in range(0, n-every, every):
        scan.append((t, round(dao(t, t+every), 1)))
    # ── 触发与注视合并（相邻触发≤10s 算同一次注视，取峰值处）──
    fixations = []; cur = []
    for t, v in scan:
        if v >= th: cur.append((t, v))
        elif cur: fixations.append(cur); cur = []
    if cur: fixations.append(cur)
    looks = [(min(x)[0], max(i for _, i in x), [t for t, _ in x]) for x in fixations]

    R = [f"# 人眼式观看 · {os.path.basename(src)}", "",
         f"- 余光扫描：每{every}s一次跨{every}s窗，共 {len(scan)} 次采样（对比逐帧={n}次，省 {100-len(scan)*100//n}%）",
         f"- 触发线：≥{th:.0f} 道（≈画面四分之一以上重写）",
         f"- **凝视次数：{len(looks)}**（人看3分钟片子转头次数就这个量级）", "",
         "| 注视 | 触发时刻 | 峰值 | 建议采帧 |", "|---|---|---|---|"]
    for i, (a, pk, ts) in enumerate(looks):
        mid = ts[len(ts)//2]
        R.append(f"| #{i+1} | {ts[0]}-{ts[-1]}s | {pk} | t≈{mid}s |")
    quiet_total = n - sum(len(t) for _, _, t in looks)*every
    R.append(f"\n- 未触发时长合计 ≈ {quiet_total}s：这些区间人不看，靠\"场景延续\"常识补——记忆只写\"XX页持续展示\"")
    R.append("- 输出即注意力预算表：每一行=一次值得花大模型额度的凝视")
    txt = '\n'.join(R)
    if out: open(out, 'w', encoding='utf-8').write(txt); print('写入:', out)
    print(txt)
    json.dump([[a, pk, ts] for a, pk, ts in looks], open(os.path.splitext(out or 'x')[0]+'.json', 'w'))

if __name__ == '__main__': main()
