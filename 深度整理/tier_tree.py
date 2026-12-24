# -*- coding: utf-8 -*-
"""tier_tree.py — 档位归属树（哥哥定稿的正解形态）
公理：占用大小直接确定信息级别。成立前提：世界变化以"组合特征"成块出现（有序化）。
流程（自顶向下的条件链，不是并行六格）：
  ① 整幅 U(t) → 5档稳定段＝事件框架（邻帧同档或微变＝同一事件持续；跳变＝换幕）
  ② 每个5档段内：区域网格按"符合该段语境"筛出4档子事件（段内显著偏离区）
  ③ 4档子事件区间内再往下收：3→2→1，逐级只在上级选中的时空窗里测
  ④ 输出树——每个节点带 [时间区间, 空间区间, 峰值档, 稳定证据]
用法：python tier_tree.py <帧目录> [--grid 6] [--anchor 170] --out r.md
"""
import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pixel_tier import read_png

def region_U(A, B, w, h, x0, y0, x1, y1):
    P = 0; sumd = 0.0
    for y in range(y0, y1):
        row = y*w
        for x in range(x0, x1):
            pa = A[row+x]; pb = B[row+x]
            la = (pa[0]+pa[1]+pa[2])/3; lb = (pb[0]+pb[1]+pb[2])/3
            d = abs(la-lb)
            if d > 8:
                P += 1; sumd += d/255
    return P*(sumd/P if P else 0)

DAO_EDGES = [0.5, 2, 6, 20, 50]   # 档1..5 下界（道）
def dao2tier(d):
    t = 0
    for i, e in enumerate(DAO_EDGES):
        if d >= e: t = i+1
    return t

def seg_flat(series, th_frac=0.35):
    """把序列切成'稳定段'：相邻值相对变化超阈值即断段（尖峰前后都断）。"""
    segs = []; s = 0
    for i in range(1, len(series)+1):
        if i == len(series):
            segs.append((s, i)); break
        a, b = series[i-1], series[i]
        base = max(sum(series[max(0,i-3):i])/min(3, i), 1e-9)
        if abs(b-a)/base > th_frac and (b >= DAO_EDGES[0] or a >= DAO_EDGES[0]):
            segs.append((s, i)); s = i
    return segs

def merge_same_tier(segs, tiers):
    """相邻同档段合并——否则每个尖峰把静段撕成碎片，段内统计失去意义"""
    out = []
    for a, b in segs:
        tt = {tiers[i] for i in range(a, b)}
        t = min(tt) if len(tt) == 1 else -1   # 混合段不并
        if out and t >= 0 and out[-1][2] == t and out[-1][1] == a:
            out[-1] = (out[-1][0], b, t)
        else:
            out.append((a, b, t))
    return [(a, b) for a, b, _ in out]

def trace_events(whole, tiers, min_gap=2):
    """尖峰回溯：事件＝一次完整起落（rise→peak→fall回基线），不是单帧切片。
    基线取全序列中位数；连续低谷≥min_gap 才算回到基线（防噪声抖动切碎）。"""
    base = sorted(whole)[len(whole)//2]
    lo_th = max(base*1.5, DAO_EDGES[0]*0.5)   # "在基线附近"的判据
    evs = []; i = 0; n = len(whole)
    while i < n:
        if whole[i] <= lo_th:
            # 静段：数到下一个非静帧
            j = i
            while j < n and whole[j] <= lo_th: j += 1
            evs.append({'kind': 'quiet', 'span': (i, j)})
            i = j
        else:
            # 起跳：找到回落点（含短抖容忍）
            j = i; last_hi = i
            while j < n:
                if whole[j] > lo_th: last_hi = j
                elif j - last_hi >= min_gap: break
                j += 1
            span = (i, min(j, n))
            pk = max(whole[span[0]:span[1]])
            rise = [k for k in range(span[0], span[1]) if whole[k] == pk][0]
            evs.append({'kind': 'event', 'span': span, 'peak_dao': pk,
                        'tier': dao2tier(pk), 'shape': ('爬升' if rise > span[0] else '尖峰')})
            i = max(j, last_hi+1)
    return evs

def main():
    args = sys.argv[1:]
    src = args[0]
    out = args[args.index('--out')+1] if '--out' in args else None
    G = int(args[args.index('--grid')+1]) if '--grid' in args else 6
    anchor = float(args[args.index('--anchor')+1]) if '--anchor' in args else 170.0
    files = sorted(glob.glob(os.path.join(src, '*.png')))
    if len(files) < 3: print('帧不足'); sys.exit(1)
    imgs = []; w = h = None
    for f in files:
        wi, hi, px = read_png(f)
        if w is None: w, h = wi, hi
        imgs.append(px)
    n = len(imgs)-1
    cw, ch = w//G, h//G

    # 逐帧对：整幅U + 每格U（一次算全，下级只查询不重算）
    whole = []; grid = []
    for i in range(1, len(imgs)):
        cells = [[region_U(imgs[i-1], imgs[i], w, h, gx*cw, gy*ch, (gx+1)*cw, (gy+1)*ch)
                  for gx in range(G)] for gy in range(G)]
        gu = [[v/anchor for v in row] for row in cells]
        grid.append(gu)
        whole.append(sum(v for row in gu for v in row))

    tiers = [dao2tier(v) for v in whole]

    # ① 事件框架＝一次完整起落（回溯式追踪），静段独立成"持续态节点"
    #    教训（前两轮）：前向切段把尖峰撕成单帧碎片，"事件"必须是 rise→peak→fall 整体
    events = []
    for ev in trace_events(whole, tiers):
        a, b = ev['span']
        if ev['kind'] == 'quiet':
            events.append({'span': (a, b), 'dur': b-a, 'med_dao': 0.0, 'peak_dao': 0.0,
                           'tier': 0, 'stable': True, 'subs': [], 'kind': '持续'})
            continue
        seg_whole = whole[a:b]
        peak = ev['peak_dao']; med = sorted(seg_whole)[len(seg_whole)//2]
        # ② 事件的空间结构：峰值帧上哪些格子贡献了占用（"从哪动到哪"的证据）
        sub = []
        kmax = max(range(a, b), key=lambda k: whole[k])
        cellvals = {(gx, gy): grid[kmax][gy][gx] for gy in range(G) for gx in range(G)}
        hot = sorted(((c, m) for c, m in cellvals.items() if m >= 0.3), key=lambda x: -x[1])
        # ③ 持续/周期判定用事件全程格子序列（不只峰值帧）
        for c, m in hot[:5]:
            seq = [grid[k][c[1]][c[0]] for k in range(a, b)]
            persist = sum(1 for v in seq if v >= 0.3)
            shape = ('持续' if persist >= len(seq)*0.6 else
                     '周期' if persist >= 2 and len(seq) >= 4 else '瞬发')
            sub.append({'cell': c, 'mean_dao': round(m,2), 'tier': dao2tier(m), 'shape': shape})
        events.append({'span': (a, b), 'dur': b-a, 'med_dao': round(med,1), 'peak_dao': round(peak,1),
                       'tier': ev['tier'], 'stable': True, 'subs': sub, 'kind': ev['shape']})

    R = [f"# 档位归属树 · {os.path.basename(src)}", "",
         f"- 帧对 {n}｜锚 {anchor:.0f}｜整幅档位序列: {''.join(str(t) for t in tiers)}", ""]
    for i, ev in enumerate(events):
        R.append(f"## 事件{i+1} [{ev['span'][0]}s–{ev['span'][1]-1}s] 档{ev['tier']}（{ev['kind']}）")
        R.append(f"- 中位 {ev['med_dao']} 道｜峰值 {ev['peak_dao']} 道｜时长 {ev['dur']} 帧对")
        if ev['subs']:
            R.append("- 下级筛选（段内显著区）:")
            for s in ev['subs']:
                gx, gy = s['cell']
                pos = ('左' if gx < G/3 else '中' if gx < 2*G/3 else '右') + ('上' if gy < G/3 else '中' if gy < 2*G/3 else '下')
                R.append(f"  - {pos}区({gx},{gy}) 均值{s['mean_dao']}道→档{s['tier']}｜形状:**{s['shape']}**")
        else:
            R.append("- 无下级显著区（纯静止或整幅同步变化）")
        R.append("")
    txt = '\n'.join(R)
    if out: open(out,'w',encoding='utf-8').write(txt); print('写入:', out)
    print(txt)

if __name__ == '__main__': main()
