# -*- coding: utf-8 -*-
"""pixel_patch_integral.py — 像素邻域积分尺（v1.3 图片记忆第一块砖）
回答哥哥的问题：海马体能不能"通过图片一定范围的联系"整理？
先解决最基本的一步：单张图片的像素邻域信息 → 结构化统计 → 可喂 organize。

原理（与 timeflow 同构，只是把"时间轴"换成"空间轴"）：
  一阶：图像切成 patch 网格（余光粒度），每 patch 算特征向量（色相/明度/饱和/边缘密度）
  二阶：相邻 patch 特征相似度＝空间连续性；低相似处＝边界/显著物（图内的"跳变点"）
  三阶：按连通域积分——相似且相邻的 patch 并成"区域"，每区域输出：
        位置坐标(绝对) + 平均色 + 面积占比 + 邻接关系（谁挨着谁）
  → 这就是"一定范围联系的整理"：区域内部连续、区域之间用邻接边连接。
零依赖：纯 stdlib + PNG 自解码（zlib），不装 Pillow。
用法：python pixel_patch_integral.py <图片.png|jpg> [--grid 16] [--out r.md]
"""
import sys, os, zlib, struct, json, math
from collections import deque

def read_png(path):
    """最小 PNG 解码器（RGB/RGBA，8bit，非隔行）"""
    d = open(path, 'rb').read()
    assert d[:8] == b'\x89PNG\r\n\x1a\n', '不是 PNG'
    pos = 8; idat = b''; w = h = None; ctype = None
    while pos < len(d):
        ln = struct.unpack('>I', d[pos:pos+4])[0]; typ = d[pos+4:pos+8]
        data = d[pos+8:pos+8+ln]
        if typ == b'IHDR':
            w, h, depth, ctype = struct.unpack('>IIBB', data[:10])
            assert depth == 8 and ctype in (2, 6), f'仅支持8bit RGB/RGBA，得到 depth={depth} type={ctype}'
        elif typ == b'IDAT': idat += data
        elif typ == b'IEND': break
        pos += 12 + ln
    raw = zlib.decompress(idat)
    ch = 3 if ctype == 2 else 4
    stride = w * ch
    px = [[0]*ch for _ in range(w*h)]
    prev = bytearray(stride)
    o = 0
    for y in range(h):
        ft = raw[o]; o += 1
        line = bytearray(raw[o:o+stride]); o += stride
        if ft == 1:
            for i in range(ch, stride): line[i] = (line[i] + line[i-ch]) & 255
        elif ft == 2:
            for i in range(stride): line[i] = (line[i] + prev[i]) & 255
        elif ft == 3:
            for i in range(stride):
                a = line[i-ch] if i >= ch else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 255
        elif ft == 4:
            for i in range(stride):
                a = line[i-ch] if i >= ch else 0
                b = prev[i]; c = prev[i-ch] if i >= ch else 0
                p = a + b - c
                pa, pb, pc = abs(p-a), abs(p-b), abs(p-c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 255
        for x in range(w):
            px[y*w+x] = list(line[x*ch:x*ch+ch])
        prev = line
    return w, h, px

def rgb_to_hsl(r, g, b):
    r, g, b = r/255, g/255, b/255
    mx, mn = max(r,g,b), min(r,g,b); l = (mx+mn)/2
    if mx == mn: hh = s = 0.0
    else:
        dd = mx-mn
        s = dd/(2-mx-mn) if l > .5 else dd/(mx+mn)
        if mx == r: hh = ((g-b)/dd + (6 if g < b else 0))/6
        elif mx == g: hh = ((b-r)/dd + 2)/6
        else: hh = ((r-g)/dd + 4)/6
    return hh*360, s, l

def patch_features(img, w, h, gx, gy, gw, gh):
    """一个 patch 的特征：色相向量(sin,cos)+明度+边缘密度＋背景度（方差/极差）"""
    hs, ss, ls = [], [], []
    edge = 0; n = 0
    for yy in range(gy, min(gy+gh, h)):
        for xx in range(gx, min(gx+gw, w)):
            p = img[yy*w+xx]
            hh, s, l = rgb_to_hsl(p[0], p[1], p[2])
            hs.append(hh); ss.append(s); ls.append(l); n += 1
            if xx+1 < w:
                q = img[yy*w+xx+1]
                edge += abs((p[0]+p[1]+p[2]) - (q[0]+q[1]+q[2])) / 765
    mean_h = sum(hs)/n; mean_s = sum(ss)/n; mean_l = sum(ls)/n
    rad = math.radians(mean_h)
    # 背景度＝明度离散程度：平坦天空/暗背景方差极低，主体区有脸/衣/蒸汽高方差。
    # 纯 cos 会被"同色调不同内容"骗过（96% 巨区案），必须加这条正交轴。
    var_l = sum((l-mean_l)**2 for l in ls)/n
    return [math.cos(rad)*mean_s, math.sin(rad)*mean_s, mean_l, edge/n, math.sqrt(var_l)]

def cos(a, b):
    # 特征第5维（背景度/方差）是正交硬轴：差异大直接判边界，不让 cos 平滑掉
    if abs(a[4] - b[4]) > 0.08: return 0.0
    dot = sum(x*y for x, y in zip(a[:4], b[:4]))
    na = math.sqrt(sum(x*x for x in a[:4])); nb = math.sqrt(sum(x*x for x in b[:4]))
    return dot/(na*nb) if na and nb else 0

def main():
    args = sys.argv[1:]
    if not args: print(__doc__); sys.exit(1)
    path = args[0]
    grid = int(args[args.index('--grid')+1]) if '--grid' in args else 16
    out = args[args.index('--out')+1] if '--out' in args else None
    # 变化档位锁定（哥哥补定）：--lock 指定上一份区域json → 本帧逐区匹配算变化率并分档
    lockf = args[args.index('--lock')+1] if '--lock' in args else None

    ext = os.path.splitext(path)[1].lower()
    if ext != '.png':
        print('本原型先吃 PNG（零依赖解码）；JPG 等接入 Pillow 再扩。'); sys.exit(1)
    w, h, px = read_png(path)
    pw, ph = max(w//grid, 1), max(h//grid, 1)
    cols, rows = grid, grid
    feats = []
    for ry in range(rows):
        row = []
        for rx in range(cols):
            row.append(patch_features(px, w, h, rx*pw, ry*ph, pw, ph))
        feats.append(row)

    # 二阶：相邻 patch cos（空间连续性场）
    simH = [[cos(feats[y][x], feats[y][x+1]) for x in range(cols-1)] for y in range(rows)]
    simV = [[cos(feats[y][x], feats[y+1][x]) for x in range(cols)] for y in range(rows-1)]
    allsim = [v for r_ in simH for v in r_] + [v for r_ in simV for v in r_]
    m = sum(allsim)/len(allsim)
    sd = math.sqrt(sum((x-m)**2 for x in allsim)/len(allsim))
    # 双条件切点：既要是相对低谷（<mean−1σ），也要真的不相似（<0.85）——
    # 否则 cos 尺度压缩会把弱差异全判成"连续"，整图并成一个巨区（实测 96.5% 背景案）
    cut = min(m - 1.0*sd, 0.85)

    # 三阶：连通域积分（BFS，跨过边界边不合并）
    seen = [[False]*cols for _ in range(rows)]
    regions = []
    for sy in range(rows):
        for sx in range(cols):
            if seen[sy][sx]: continue
            q = deque([(sx, sy)]); seen[sy][sx] = True; cells = []
            while q:
                cx, cy = q.popleft(); cells.append((cx, cy))
                for dx, dy, smap, lim in ((1,0,simH,(cols-1,rows)), (-1,0,simH,(cols-2,rows)),
                                          (0,1,simV,(cols,rows-1)), (0,-1,simV,(cols,rows-2))):
                    nx, ny = cx+dx, cy+dy
                    if 0 <= nx < cols and 0 <= ny < rows and not seen[ny][nx]:
                        ax, ay = min(cx, nx), min(cy, ny)
                        if smap is simH: s = simH[ay][ax] if ax < cols-1 else 1
                        else: s = simV[ay][ax] if ay < rows-1 else 1
                        if s >= cut:
                            seen[ny][nx] = True; q.append((nx, ny))
            regions.append(cells)
    regions.sort(key=len, reverse=True)

    # 邻接关系（区域之间的边——"一定范围内的联系"）
    rid = {}
    for i, reg in enumerate(regions):
        for c in reg: rid[c] = i
    adj = {}
    for (x, y), i in rid.items():
        for dx, dy in ((1,0),(0,1)):
            j = rid.get((x+dx, y+dy))
            if j is not None and j != i:
                key = (min(i,j), max(i,j)); adj[key] = adj.get(key, 0) + 1

    def region_desc(i):
        reg = regions[i]
        fs = [feats[cy][cx] for cx, cy in reg]
        n = len(fs)
        avg = [sum(f[k] for f in fs)/n for k in range(4)]
        hue = (math.degrees(math.atan2(avg[1], avg[0])) + 360) % 360
        sat = math.hypot(avg[0], avg[1])
        xs = [c[0] for c in reg]; ys = [c[1] for c in reg]
        area = round(n/(cols*rows)*100, 1)
        pos = ('左' if sum(xs)/n < cols/2 else '右') + ('上' if sum(ys)/n < rows/2 else '下')
        return {'hue': round(hue), 'sat': round(sat, 2), 'lum': round(avg[2], 2),
                'edge': round(avg[3], 3), 'area%': area, 'pos': pos, 'cells': n,
                'cx': sum(xs)/n/cols, 'cy': sum(ys)/n/rows}

    R = [f"# 像素邻域积分报告 · {os.path.basename(path)}\n",
         f"> 图 {w}×{h}｜网格 {cols}×{rows}（patch {pw}×{ph}px）｜空间连续性均值 {m:.3} σ {sd:.3}｜边界切点 {cut:.3}",
         f"\n## 一阶：patch 特征场已全量计算（{cols*rows} 格，色相向量+明度+饱和+边缘密度）",
         f"\n## 二阶：空间跳变（低于切点的相邻对＝区域边界）",
         f"- 横向边界 {sum(1 for r_ in simH for v in r_ if v < cut)} 处｜纵向边界 {sum(1 for r_ in simV for v in r_ if v < cut)} 处",
         f"\n## 三阶：连通域积分 → {len(regions)} 个区域（这就是'一定范围联系的整理'）\n"]
    for i, reg in enumerate(regions[:10]):
        d = region_desc(i)
        neigh = sorted({(a if a != i else b_) for (a, b_), cnt in adj.items() if i in (a, b_)} - {i})
        R.append(f"### 区域{i}（占图 {d['area%']}%，位于{d['pos']}）")
        R.append(f"- 色相 {d['hue']}° 饱和 {d['sat']} 明度 {d['lum']} 边缘密度 {d['edge']}")
        R.append(f"- 邻接区域：{neigh if neigh else '无（孤立块）'}\n")
    R.append("## 结论")
    total_cells = sum(len(r) for r in regions)
    big = regions[0]
    R.append(f"- 全部 {total_cells} 格被积入 {len(regions)} 个连通区域，最大区域占 {round(len(big)/(cols*rows)*100,1)}%")
    R.append(f"- 邻接边 {len(adj)} 条＝区域间的'联系'结构——可直接翻译成 organize 原子：每区域一句『位置+主色+面积+邻接』")

    # 区域指纹无条件导出（供下一帧 --lock 用）
    jout = (out or path)
    jout = os.path.splitext(jout)[0] + '.regions.json'
    fingerprint = {'image': os.path.basename(path),
                   'regions': [{'id': i, 'cx': round(region_desc(i)['cx'], 3), 'cy': round(region_desc(i)['cy'], 3),
                                'hue': region_desc(i)['hue'], 'sat': region_desc(i)['sat'],
                                'lum': region_desc(i)['lum'], 'edge': region_desc(i)['edge'],
                                'area%': region_desc(i)['area%']} for i in range(min(len(regions), 12))]}
    json.dump(fingerprint, open(jout, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('区域指纹:', jout)

    # ── 变化档位锁定＋对象匹配（哥哥补定：时间流图片按变化率分档整理顺序，能认出变化对象更好）──
    if lockf and os.path.exists(lockf):
        prev = json.load(open(lockf, encoding='utf-8'))
        matches = []
        for i, reg in enumerate(regions):
            d = region_desc(i)
            best = None; bestscore = -1
            for pr in prev['regions']:
                # 对象匹配三要素：中心位置近＋色相/明度近＋面积比连续
                dcx = abs(d['cx'] - pr['cx']); dcy = abs(d['cy'] - pr['cy'])
                dh = min(abs(d['hue']-pr['hue']), 360-abs(d['hue']-pr['hue']))
                score = max(0, 1-dcx*2.5) * max(0, 1-dcy*2.5) \
                        * max(0, 1-dh/90) * (0.5 + 0.5*max(0, 1-abs(d['lum']-pr['lum'])))
                if score > bestscore: bestscore, best = score, pr
            if best is not None and bestscore > 0.4:
                # 变化率＝特征向量差分范数 → 挡位（同 timeflow 自适应思想，档位固定便于跨帧比较）
                delta = math.sqrt(sum((a-b_)**2 for a, b_ in zip(
                    [d['hue']/360, d['sat'], d['lum'], d['edge'], d['area%']/100],
                    [best['hue']/360, best['sat'], best['lum'], best['edge'], best['area%']/100])))
                gear = 0 if delta < 0.03 else (1 if delta < 0.08 else (2 if delta < 0.18 else 3))
                matches.append({'region': i, 'matched_prev': best['id'], 'delta': round(delta, 3),
                                'gear': gear, 'desc': f"区域{i}(色{d['hue']}° 明{d['lum']:.2f} 占{d['area%']}%) ← 上帧区域{best['id']}"})
        moved = len(regions) - len(matches)
        R.append(f"\n## 变化档位锁定（对上帧 {os.path.basename(lockf)}）")
        R.append(f"- 匹配到变化对象 {len(matches)} 个｜无匹配（新出现/消失）≈ {moved} 个")
        order = sorted(matches, key=lambda x: -x['gear'])
        for mm in order[:8]:
            bar = '·' * mm['gear'] or '—'
            R.append(f"- 档{mm['gear']} [{bar}] Δ={mm['delta']} ｜ {mm['desc']}")
        R.append("- **整理顺序＝按档位降序排（变化大的先记）**；档0＝静止背景可跳过——这就是\"锁定变化档位\"的时间流用法")
        lock = {'image': os.path.basename(path),
                'regions': [{'id': i, 'cx': round(region_desc(i)['cx'], 3), 'cy': round(region_desc(i)['cy'], 3),
                             'hue': region_desc(i)['hue'], 'sat': region_desc(i)['sat'],
                             'lum': region_desc(i)['lum'], 'edge': region_desc(i)['edge'],
                             'area%': region_desc(i)['area%']} for i in range(min(len(regions), 12))]}

    out_text = "\n".join(R)
    if out: open(out, 'w', encoding='utf-8').write(out_text); print('写入:', out)
    else: print(out_text)
    print(f"区域数 {len(regions)} | 边界边 {sum(1 for r_ in simH for v in r_ if v<cut)+sum(1 for r_ in simV for v in r_ if v<cut)} | 邻接关系 {len(adj)}")

if __name__ == '__main__':
    main()
