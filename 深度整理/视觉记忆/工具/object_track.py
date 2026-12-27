# -*- coding: utf-8 -*-
"""object_track.py — 单物体变化追踪（五层原子的实测器）
哥哥考题：这次能做到对一个物体进行变化追踪吗？
方法：锁定一个格子，沿时间做跨度窗积分；用"与前一窗的占用差"追它的状态演变。
测试题（有真值可对）：海豹片里"深色大主体"（潜水员/船）——
  已知 e145(≈145s) 快艇在画面中部、r210/r235 水下器材在中左下、q270/q295 人在中右。
用法：python object_track.py <帧目录> --cell gx,gy --span 6 --step 2 --out r.md
"""
import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pixel_tier import read_png

def main():
    args = sys.argv[1:]
    src = args[0]
    out = args[args.index('--out')+1] if '--out' in args else None
    gx, gy = map(int, args[args.index('--cell')+1].split(','))
    span = int(args[args.index('--span')+1]) if '--span' in args else 6
    step = int(args[args.index('--step')+1]) if '--step' in args else 2
    anchor = float(args[args.index('--anchor')+1]) if '--anchor' in args else 170.0

    files = sorted(glob.glob(os.path.join(src, '*.png')))
    n = len(files)
    w = h = None; cache = {}
    def get(s):
        nonlocal w, h
        s = min(max(s, 0), n-1)
        v = cache.get(s)
        if v is None:
            wi, hi, px = read_png(files[s])
            if w is None: w, h = wi, hi
            v = px; cache[s] = v
            while len(cache) > 6: del cache[min(cache)]
        return v
    cw, ch = (w or 416)//6, (h or 234)//6
    x0, y0 = gx*cw, gy*ch

    def cell_U(A, B):
        P = 0; sumd = 0.0
        for y in range(y0, min(y0+ch, h)):
            row = y*w
            for x in range(x0, min(x0+cw, w)):
                pa = A[row+x]; pb = B[row+x]
                la = (pa[0]+pa[1]+pa[2])/3; lb = (pb[0]+pb[1]+pb[2])/3
                d = abs(la-lb)
                if d > 8: P += 1; sumd += d/255
        return P*(sumd/P if P else 0)/anchor

    # L2/L3 读数：每个 span 窗内该格的持续活动量（取窗内逐秒对的最大值＝该窗"这个物体动了多狠"）
    rows = []
    t = 0
    while t + span < n:
        peak = 0; act = 0
        for k in range(t, t+span):
            v = cell_U(get(k), get(k+1))
            peak = max(peak, v)
            act += 1 if v > 0.5 else 0
        rows.append((t, round(peak,1), act))
        t += step
    # 状态分段：按峰值带切（静<1 / 微动1-4 / 显动4-15 / 剧变>15）
    def band(v): return '静' if v<1 else ('微动' if v<4 else ('显动' if v<15 else '剧变'))
    segs=[]; cur=None; st=0
    for i,(t,pk,ac) in enumerate(rows):
        b=band(pk)
        if b!=cur:
            if cur is not None: segs.append((st, rows[i-1][0], cur))
            cur=b; st=t
    segs.append((st, rows[-1][0], cur))

    R=[f"# 物体追踪 · 格({gx},{gy}) 窗{span}s步{step}s", "",
       "| t | 峰值道数 | 活动秒 | 状态 |","|---|---|---|---|"]
    for t,pk,ac in rows:
        bar='█'*min(20,int(pk)) 
        R.append(f"| {t}s | {pk} | {ac}/{span} | {band(pk)} {bar} |")
    R.append("\n## 状态演变链（L2运动层时间线）\n")
    R.append(" → ".join(f"[{a}-{b}s]{c}" for a,b,c in segs))
    R.append("\n\n## 五层原子输出（该物体）\n")
    active_segs=[s for s in segs if s[2]!='静']
    R.append(f"- L1 载体层：目标锁定于格({gx},{gy})（画面{'左中右'[(gx//2)%3]}{'上中下'[(gy//2)%3]}区，占屏约{100//36}%）")
    R.append(f"- L2 运动层：全片该位置共 {len(active_segs)} 段活动，峰值 {max((pk for _,pk,_ in rows), default=0)} 道")
    R.append(f"- L3 关系层：见上方演变链——相邻活动段的间隔与强度比即'接近/远离/换体'线索")
    R.append(f"- L4 语境层：活动段时间戳可直接对齐场景边界表（场景边界候选.json）")
    R.append(f"- L5 推断层：候选解释需采帧验证，坐标已列出——本层不自动写入")
    txt='\n'.join(R)
    if out: open(out,'w',encoding='utf-8').write(txt); print('写入:', out)
    print('\n'.join(R[:6]), '\n...')
    print('演变链:', ' → '.join(f"[{a}-{b}s]{c}" for a,b,c in segs))

if __name__=='__main__': main()
