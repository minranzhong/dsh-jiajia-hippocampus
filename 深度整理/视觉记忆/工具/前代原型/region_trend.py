# -*- coding: utf-8 -*-
"""region_trend.py — 两级档位追踪（v1.4 原型 · 哥哥定正解）
大档位＝场景/画面状态读数，不是细节。正确序：
  ① 整幅算大档位序列 → 圈出"大档位没动"的安静帧对
  ② 只在安静帧对内跑次级格追踪——确认"静中有无小动作"，连续追踪
  ③ 大档位动了的区间不追踪：那是页切换/事件本身，直接读帧即可
用法：python region_trend.py <帧目录> [--grid 6] [--big 170] --out r.md
"""
import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))  # v1.2 整理后 pixel_tier 在上级工具/
from pixel_tier import read_png

def cell_diff(A, B, w, h, gx, gy, gw, gh):
    P = 0; sumd = 0.0
    for y in range(gy, min(gy+gh, h)):
        row = y*w
        for x in range(gx, min(gx+gw, w)):
            pa = A[row+x]; pb = B[row+x]
            la = (pa[0]+pa[1]+pa[2])/3; lb = (pb[0]+pb[1]+pb[2])/3
            if abs(la-lb) > 8:
                P += 1; sumd += abs(la-lb)/255
    return P*(sumd/P if P else 0)

def main():
    args = sys.argv[1:]
    src = args[0]
    out = args[args.index('--out')+1] if '--out' in args else None
    G = int(args[args.index('--grid')+1]) if '--grid' in args else 6
    BIG_TH = float(args[args.index('--big')+1]) if '--big' in args else 170.0  # 1道＝大档位变动线
    files = sorted(glob.glob(os.path.join(src, '*.png')))
    if len(files) < 3: print('帧不足'); sys.exit(1)
    imgs = []; w = h = None
    for f in files:
        wi, hi, px = read_png(f)
        if w is None: w, h = wi, hi
        imgs.append(px)
    cw, ch = w//G, h//G
    cells = [(gx, gy) for gy in range(G) for gx in range(G)]

    # ── 每帧对的逐格占用矩阵 ──
    frames = []
    for i in range(1, len(imgs)):
        frames.append({c: cell_diff(imgs[i-1], imgs[i], w, h, c[0]*cw, c[1]*ch, cw, ch) for c in cells})
    big = [sum(fr.values()) for fr in frames]                 # 整幅占用＝大档位输入
    quiet_idx = [i for i, v in enumerate(big) if v < BIG_TH]  # 大档位没动的帧对

    # ── 次级追踪：只吃安静帧对 ──
    pool = sorted(v for i in quiet_idx for v in frames[i].values() if v > 0)
    nf = pool[int(len(pool)*0.10)] if pool else 1
    micro_th = max(nf*8, 4)
    results = []
    for c in cells:
        seq = [frames[i][c] for i in quiet_idx]
        if not seq: continue
        nz = sum(1 for v in seq if v > micro_th)
        mean = sum(seq)/len(seq); mx = max(seq)
        active = nz >= max(2, len(seq)*0.3) and mean > micro_th*0.5
        results.append({'cell': c, 'nz%': round(100*nz/len(seq)), 'mean': round(mean,1),
                        'max': round(mx,1), 'active': active})
    act = [r for r in results if r['active']]

    R = [f"# 两级档位追踪 · {os.path.basename(src)}", "",
         f"- 帧对 {len(frames)}｜大档位线={BIG_TH:.0f}满变当量px(1道)｜安静帧对 {len(quiet_idx)}/{len(frames)} ← 只有这些进次级追踪",
         f"- 次级微变线＝噪声底×8＝{micro_th:.0f}",
         "\n## 大档位序列（前40对）",
         "- " + ' '.join(f"{v:.0f}" for v in big[:40]),
         "\n## 次级激活格（页面未换期间的局部动点）"]
    if act:
        for r in sorted(act, key=lambda x:-x['mean']):
            gx, gy = r['cell']
            pos = ('左' if gx < G/3 else '中' if gx < 2*G/3 else '右') + ('上' if gy < G/3 else '中' if gy < 2*G/3 else '下')
            bar = '█'*min(12, int(r['mean']/max(micro_th,1)))
            R.append(f"- **{pos}区**({gx},{gy}) 越线率{r['nz%']}% 均值{r['mean']} 峰{r['max']} {bar}")
        R.append("\n→ ✓ 大档位说『页面没换』，次级层说『但这块一直在动』——静段内连续局部追踪成立")
    else:
        top6 = ', '.join(f"({r['cell'][0]},{r['cell'][1]})m{r['mean']}" for r in sorted(results, key=lambda x:-x['mean'])[:6])
        R.append(f"- 无（安静帧对内所有格均低于微变线）。全格top：{top6}")
        R.append("\n→ ○ 该素材静段确认真静止；翻页弧光若为一次性动效则不构成『持续微动』，属正确排除")
    txt = '\n'.join(R)
    if out: open(out,'w',encoding='utf-8').write(txt); print('写入:', out)
    print(txt)

if __name__ == '__main__': main()
