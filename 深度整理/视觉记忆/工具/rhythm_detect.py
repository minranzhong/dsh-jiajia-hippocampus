# -*- coding: utf-8 -*-
"""rhythm_detect.py — 本能节律通道（疑点⑭/行为谱"周期本能0命中"的补法）
原理：本能运动=刻板节律=占用序列的周期分量。1fps 看不见(奈奎斯特)，
在疑似活动段加密到 4fps 后对占用序列做归一化自相关：
  r(k) = Σ(v_t-μ)(v_{t+k}-μ) / Σ(v_t-μ)²
主峰 lag=k 且 r≥0.4 → 周期本能候选，周期=k/fps 秒。
同时报 top-3 活跃格的局部 ACF（划水/摆尾常是局部节律，全幅会被稀释）。
用法：python rhythm_detect.py <密集帧目录> --fps 4 [--out r.md]
"""
import sys, os, glob, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pixel_tier import read_png

def acf(v):
    n = len(v)
    if n < 8: return {}
    m = sum(v)/n
    den = sum((x-m)**2 for x in v)
    if den <= 0: return {}
    out = {}
    for k in range(2, n//2+1):
        num = sum((v[t]-m)*(v[t+k]-m) for t in range(n-k))
        out[k] = num/den
    return out

def main():
    args = sys.argv[1:]
    src = args[0]
    fps = float(args[args.index('--fps')+1]) if '--fps' in args else 4.0
    out = args[args.index('--out')+1] if '--out' in args else None
    files = sorted(glob.glob(os.path.join(src, '*.png')))
    N = len(files)
    w = h = None; cache = {}
    def get(s):
        nonlocal w, h
        v = cache.get(s)
        if v is None:
            wi, hi, px = read_png(files[s])
            if w is None: w, h = wi, hi
            v = px; cache[s] = v
            while len(cache) > 6: del cache[min(cache)]
        return v
    G = 6
    def frame_daos(a, b):
        A = get(a); B = get(b)
        cw, ch = w//G, h//G
        cells = [0.0]*(G*G); whole = 0.0
        for gy in range(G):
            for gx in range(G):
                P = 0; sumd = 0.0
                x0, y0 = gx*cw, gy*ch
                for y in range(y0, min(y0+ch, h)):
                    row = y*w
                    for x in range(x0, min(x0+cw, w)):
                        pa = A[row+x]; pb = B[row+x]
                        la = (pa[0]+pa[1]+pa[2])/3; lb = (pb[0]+pb[1]+pb[2])/3
                        d = abs(la-lb)
                        if d > 8: P += 1; sumd += d/255
                dao = (P*(sumd/P if P else 0))/170.0
                cells[gy*G+gx] = dao; whole += dao
        return whole, cells
    whole_seq = []; cell_seq = [[] for _ in range(G*G)]
    for t in range(N-1):
        wh, cs = frame_daos(t, t+1)
        whole_seq.append(wh)
        for k in range(G*G): cell_seq[k].append(cs[k])
    R = [f"# 本能节律检测 · {os.path.basename(src)}（{N}帧@{fps}fps）", ""]
    rw = acf(whole_seq)
    if rw:
        kbest = max(rw, key=rw.get)
        R.append(f"- 全幅占用 ACF 主峰：lag={kbest}（周期 {kbest/fps:.2f}s）强度 r={rw[kbest]:.2f}"
                 + ("  → **周期本能候选**" if rw[kbest] >= 0.4 else "  → 无显著周期"))
    else:
        R.append("- 全幅序列过短/恒定，ACF 不可算")
    # 局部节律：均值最高的3格
    means = [(sum(c)/len(c), k) for k, c in enumerate(cell_seq)]
    means.sort(reverse=True)
    R.append("\n## 局部活跃格 ACF（top3）")
    hits = []
    for mv, k in means[:3]:
        rk = acf(cell_seq[k])
        if not rk: continue
        kb = max(rk, key=rk.get)
        gx, gy = k % G, k//G
        tag = "**周期本能候选**" if rk[kb] >= 0.4 else "无显著周期"
        R.append(f"- 格({gx},{gy}) 均值{mv:.2f}道：lag={kb}（{kb/fps:.2f}s）r={rk[kb]:.2f} → {tag}")
        if rk[kb] >= 0.4: hits.append((gx, gy, kb, round(rk[kb], 2)))
    R.append("\n## 判读")
    if hits:
        R.append(f"- ✓ 检出局部节律 {len(hits)} 处：本能/机械周期运动签名（划水/摆尾/咀嚼/引擎振动类）")
        R.append("- 与行为谱合并规则：静息+无节律＝放松；平移+节律＝游动/行走；爆发+节律后回落＝捕食尝试")
    else:
        R.append("- ○ 该窗口无显著周期：若为静息段属预期（放松无节律）；若预期有动作则采样仍不足或动作非周期")
    txt = '\n'.join(R)
    if out: open(out, 'w', encoding='utf-8').write(txt); print('写入:', out)
    print(txt)

if __name__ == '__main__': main()
