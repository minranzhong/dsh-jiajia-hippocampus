# -*- coding: utf-8 -*-
"""tier_calculus.py — 档位层微积分（哥哥定正解：微积分用在公理档位上，不是原始占用上）
三层积分链：
  ① 一重积分（帧→结构）：帧对 → 每格档位场 T(c,t)∈{0..5} ＋ 上层整幅档 T_w(t)；
     沿时间累积＝档位轨迹结构（邻帧积分＝完整变化的数学建模）
  ② 二重积分（线性变化→轨迹）：对 T_w 做分段线性分解，每段线性变化＝一个对象
     （斜率/档位带/时长/下层构型向量/活性 centroid 漂移）；线性段序列＝整体变化轨迹
  ③ 同构分类（结构→变化类型）：
       上层同＋下层同        ＝ 同变化状态（复现）
       线性部分档位相似      ＝ 同构变化（同类型不同实例，如运动/翻页/循环）
     同构族＝不看细节即可识别的"语义抽象变化信号"（重复/周期/平移）
裁决记录（哥哥 2026-12-25 疑点⑫）：线性拟合不吃档内小数——小数可能是档位切换萌芽、
对高等数学不友好、当前精度够用；slope 只取整数，要更细分辨率换更细时间窗/自适应抽帧。
用法：python tier_calculus.py <帧目录> [--grid 6] --out r.md
"""
import sys, os, glob, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pixel_tier import read_png

TIER_EDGES = [0.5, 2, 6, 20, 50]
def dao2tier(d):
    t = 0
    for i, e in enumerate(TIER_EDGES):
        if d >= e: t = i + 1
    return t

def cos(a, b):
    if not any(a) or not any(b): return 1.0 if (not any(a) and not any(b)) else 0.0
    dot = sum(x*y for x, y in zip(a, b))
    na = math.sqrt(sum(x*x for x in a)); nb = math.sqrt(sum(x*x for x in b))
    return dot/(na*nb) if na and nb else 0.0

def main():
    args = sys.argv[1:]
    src = args[0]
    G = int(args[args.index('--grid')+1]) if '--grid' in args else 6
    out = args[args.index('--out')+1] if '--out' in args else None
    files = sorted(glob.glob(os.path.join(src, '*.png')))
    N = len(files)
    w = h = None; cache = {}
    def get(s):
        nonlocal w, h
        s = min(max(s, 0), N-1)
        v = cache.get(s)
        if v is None:
            wi, hi, px = read_png(files[s])
            if w is None: w, h = wi, hi
            v = px; cache[s] = v
            while len(cache) > 8: del cache[min(cache)]
        return v
    # ── ① 档位场 ──
    Tw = []; Tc = []
    for t in range(N-1):
        A = get(t); B = get(t+1)
        if w is None: w, h = read_png(files[0])[:2]
        cw, ch = w//G, h//G
        vec = [0.0]*(G*G); whole = 0.0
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
                vec[gy*G+gx] = dao2tier(dao); whole += dao
        Tw.append(dao2tier(whole)); Tc.append(vec)
        if t % 40 == 0: print(f"  积分 {t}/{N-1}", flush=True)

    # ── ② 分段线性（线性变化对象）──
    d = [Tw[t+1]-Tw[t] for t in range(len(Tw)-1)]
    pieces = []; a = 0
    for i in range(1, len(d)+1):
        if i == len(d) or d[i] != d[i-1]:
            if i - a >= 1:
                pieces.append({'a': a, 'b': i, 'slope': d[a] if a < len(d) else 0})
            a = i
    # 防抖合并：只并"斜率为0的长度1碎段"——非零斜率段（尖峰的+/-坡）是信号本体，绝不合并
    # （首版bug：无差别合并把尖峰吞进平段，band变成0-5的假平段）
    merged = []
    for p in pieces:
        if merged and (p['b']-p['a'] == 1) and p['slope'] == 0 and merged[-1]['slope'] == 0:
            merged[-1]['b'] = p['b']
        else: merged.append(dict(p))
    pieces = merged
    for p in pieces:
        seg = slice(p['a'], p['b']+1)
        band = (min(Tw[seg]), max(Tw[seg]))
        n = p['b']-p['a']+1
        cellmean = [sum(Tc[t][k] for t in range(p['a'], min(p['b']+1, len(Tc))))/max(1, min(p['b']+1, len(Tc))-p['a']) for k in range(G*G)]
        # 活性 centroid 漂移（平移运动信号）
        cxs = []; cys = []; ts = []
        for t in range(p['a'], min(p['b']+1, len(Tc))):
            act = [k for k in range(G*G) if Tc[t][k] >= 2]
            if len(act) >= 1:
                cxs.append(sum(k % G for k in act)/len(act)); cys.append(sum(k//G for k in act)/len(act)); ts.append(t)
        drift = 0.0
        if len(ts) >= 3:
            mt = sum(ts)/len(ts); mx = sum(cxs)/len(cxs)
            den = sum((t-mt)**2 for t in ts)
            if den > 0:
                sl = sum((t-mt)*(x-mx) for t, x in zip(ts, cxs))/den
                pred = [mx+sl*(t-mt) for t in ts]
                ssr = sum((x-q)**2 for x, q in zip(cxs, pred)); sst = sum((x-mx)**2 for x in cxs)
                r2 = 1-ssr/sst if sst > 0 else 0
                if r2 > 0.7 and abs(sl)*(len(ts)-1) >= 1.0: drift = round(sl, 2)
        # 构型密度＝该段内"档≥2的格子占比"均值：密＝全场同动(运镜/环境)，疏＝局部物体动
        dens = 0.0
        cnt = 0
        for t in range(p['a'], min(p['b']+1, len(Tc))):
            dens += sum(1 for k in range(G*G) if Tc[t][k] >= 2)/(G*G); cnt += 1
        dens = round(dens/cnt, 2) if cnt else 0.0
        p.update({'band': band, 'cellvec': [round(v, 2) for v in cellmean], 'drift': drift, 'n': n, 'dens': dens})

    # ── ③ 同构分类 ──
    fams = []   # 每族: {kind, members}
    assign = {}
    for i, p in enumerate(pieces):
        placed = False
        for f in fams:
            q = pieces[f['members'][0]]
            same_slope = (p['slope'] == q['slope'])
            band_same = p['band'] == q['band']
            band_near = abs(p['band'][0]-q['band'][0]) <= 1 and abs(p['band'][1]-q['band'][1]) <= 1
            c = cos(p['cellvec'], q['cellvec'])
            # 哥哥口径：上层同＋下层同＝同状态复现；线性部分档位相似＝同构变化（与空间构型无关）
            if same_slope and band_same and c >= 0.85:
                f['members'].append(i); f['kind'] = '同状态复现'; assign[i] = f; placed = True; break
            if same_slope and band_near:
                if f['kind'] != '同状态复现':
                    f['members'].append(i); f['kind'] = f['kind'] or '同构变化'; assign[i] = f; placed = True; break
        if not placed:
            f = {'members': [i], 'kind': None}; fams.append(f); assign[i] = f
    for f in fams:
        if f['kind'] is None: f['kind'] = '新结构'

    R = [f"# 档位层微积分 · {os.path.basename(src)}", "",
         f"- 帧对 {N-1}｜上层档序列: {''.join(map(str, Tw))}",
         f"- 线性段 {len(pieces)} 个｜同构族 {sum(1 for f in fams if f['kind']!='新结构')} 个", "",
         "## 线性变化对象（二重积分产物）", "",
         "| # | 区间 | 斜率 | 档位带 | centroid漂移 | 构型密度 | 族判定 |", "|---|---|---|---|---|---|---|"]
    for i, p in enumerate(pieces):
        R.append(f"| {i} | {p['a']}-{p['b']}s | {p['slope']:+d} | {p['band'][0]}-{p['band'][1]} | {p['drift']} | {p['dens']} | {assign[i]['kind']}(族{fams.index(assign[i])}) |")
    R += ["", "## 同构族（不看细节的变化类型识别）", ""]
    for fi, f in enumerate(fams):
        if len(f['members']) < 2: continue
        ms = f['members']
        R.append(f"- 族{fi}【{f['kind']}】×{len(ms)}：段 " + ','.join(str(m) for m in ms[:12]) +
                 (f"｜漂移={pieces[ms[0]]['drift']}" if pieces[ms[0]]['drift'] else ""))
    drifts = [i for i, p in enumerate(pieces) if p['drift']]
    if drifts:
        R.append(f"\n- **平移运动信号**：段 {drifts} 的活性centroid线性漂移（R²>0.7且位移≥1格）＝有物体在画面里走位")
    txt = '\n'.join(R)
    jout = (out or 'tier_calc.json').rsplit('.', 1)[0] + '.json'
    json.dump({'pieces': [{k: p[k] for k in ('a','b','slope','band','drift','dens','n')} for p in pieces],
               'fams': [{'kind': f['kind'], 'members': f['members']} for f in fams],
               'Tw': Tw}, open(jout, 'w', encoding='utf-8'), ensure_ascii=False)
    print('json:', jout)
    if out: open(out, 'w', encoding='utf-8').write(txt); print('写入:', out)
    print(txt[:2500])

if __name__ == '__main__': main()
