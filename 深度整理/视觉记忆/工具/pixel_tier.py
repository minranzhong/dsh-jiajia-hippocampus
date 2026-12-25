# -*- coding: utf-8 -*-
"""pixel_tier.py — 两图档位直读器（视觉变化档位表 v1 的实现）
简单粗暴：两张同尺寸图 → 数变化像素×变化深度 → 除苹果锚 → 报档。
无多图逻辑、无分解、无语义。

用法：python pixel_tier.py <A.png> <B.png> [--anchor 3400] [--out r.md]
仅支持 PNG（零依赖解码，复用 pixel_patch_integral 的读取器）。
"""
import sys, os, zlib, struct, math

def read_png(path):
    d = open(path, 'rb').read()
    assert d[:8] == b'\x89PNG\r\n\x1a\n', '不是 PNG'
    pos = 8; idat = b''; w = h = None; ctype = None
    while pos < len(d):
        ln = struct.unpack('>I', d[pos:pos+4])[0]; typ = d[pos+4:pos+8]
        data = d[pos+8:pos+8+ln]
        if typ == b'IHDR':
            w, h, depth, ctype = struct.unpack('>IIBB', data[:10])
            assert depth == 8 and ctype in (2, 6), f'仅支持8bit RGB/RGBA: depth={depth} type={ctype}'
        elif typ == b'IDAT': idat += data
        elif typ == b'IEND': break
        pos += 12 + ln
    raw = zlib.decompress(idat)
    ch = 3 if ctype == 2 else 4
    stride = w * ch
    px = [None] * (w*h)
    prev = bytearray(stride); o = 0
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
            px[y*w+x] = line[x*ch:x*ch+ch]
        prev = line
    return w, h, px

def hue_of(r, g, b):
    r, g, b = r/255, g/255, b/255
    mx, mn = max(r,g,b), min(r,g,b)
    if mx == mn: return -1.0
    dd = mx - mn
    if mx == r: hh = ((g-b)/dd + (6 if g < b else 0))/6
    elif mx == g: hh = ((b-r)/dd + 2)/6
    else: hh = ((r-g)/dd + 4)/6
    return hh*360

TIERS = [(0, 0.5), (1, 2), (2, 6), (3, 20), (4, 50), (5, float('inf'))]
TIER_MEANING = {0:'基本没变',1:'一个小东西动了一下',2:'有明确的事在发生',
                3:'场面级变化（多人/大范围动作）',4:'画面大半换了（转场/局势）',5:'几乎整幅重写'}

def main():
    args = [a for a in sys.argv[1:]]
    if len(args) < 2 or args[0].startswith('--'): print(__doc__); sys.exit(1)
    fa, fb = args[0], args[1]
    anchor = float(args[args.index('--anchor')+1]) if '--anchor' in args else 3400.0
    out = args[args.index('--out')+1] if '--out' in args else None

    wa, ha, A = read_png(fa); wb, hb, B = read_png(fb)
    if (wa, ha) != (wb, hb):
        # 粗暴规则：不同尺寸先等比缩到较小者（最近邻即可）
        W, H = min(wa, wb), min(ha, hb)
        def resample(px, w, h):
            q = [None]*(W*H)
            for y in range(H):
                sy = min(h-1, int(y*h/H))
                for x in range(W):
                    sx = min(w-1, int(x*w/W))
                    q[y*W+x] = px[sy*w+sx]
            return q
        A = resample(A, wa, ha); B = resample(B, wb, hb); w, h = W, H
    else:
        w, h = wa, ha

    P = 0; sumd = 0.0; sx = 0.0; sy = 0.0; sxx = 0.0; syy = 0.0
    n = w*h
    for i in range(n):
        pa, pb = A[i], B[i]
        la = (pa[0]+pa[1]+pa[2])/3; lb = (pb[0]+pb[1]+pb[2])/3
        dl = abs(la-lb)/255
        h1 = hue_of(pa[0],pa[1],pa[2]); h2 = hue_of(pb[0],pb[1],pb[2])
        dh = 0.0
        if h1 >= 0 and h2 >= 0:
            dd = abs(h1-h2)
            dh = min(dd, 360-dd)/180
        changed = (abs(la-lb) > 8) or (h1 >= 0 and h2 >= 0 and min(abs(h1-h2), 360-abs(h1-h2)) > 15)
        if changed:
            d = max(dl, dh)
            P += 1; sumd += d
            x = i % w; y = i // w
            sx += x*d; sy += y*d; sxx += x*x*d; syy += y*y*d

    U = P * (sumd/P if P else 0)          # 面积×平均深度
    dao = U / anchor
    tier = 0
    for t, hi in TIERS:
        if dao < hi: tier = t; break
    # 变化质心与散布半径
    cx = cy = rx = ry = 0
    if P:
        md = sumd/P
        cx, cy = sx/sumd, sy/sumd
        vx = max(sxx/sumd - cx*cx, 0); vy = max(syy/sumd - cy*cy, 0)
        rx, ry = math.sqrt(vx)/w, math.sqrt(vy)/h
    pos = ('左' if cx/w < .4 else '右' if cx/w > .6 else '中') + ('上' if cy/h < .4 else '下' if cy/h > .6 else '央')
    spread = '集中' if max(rx,ry) < .15 else ('铺开' if max(rx,ry) < .3 else '遍布全幅')

    R = [f"# 两图档位直读 · {os.path.basename(fa)} vs {os.path.basename(fb)}",
         f"\n- 图尺寸对齐后 {w}×{h}｜噪声门 ΔL>8/255 或 ΔH>15°",
         f"- 变化像素 P = {P:,}（占图 {100*P/n:.1f}%）｜平均深度 D̄ = {(sumd/P if P else 0):.3f}",
         f"- **占用 U = {U:,.0f} 满变当量像素｜÷ 锚 {anchor:,.0f} ＝ {dao:.2f} 道**",
         f"\n## 判定：**档 {tier} —— {TIER_MEANING[tier]}**",
         f"\n- 变化位置：{pos}区，{spread}（散布半径 x{rx:.2f}/y{ry:.2f}）",
         "\n- 档位＝纯占用读数；是什么事件由后续常识字典查，本表不管。"]
    txt = "\n".join(R)
    if out: open(out, 'w', encoding='utf-8').write(txt); print('写入:', out)
    else: print(txt)
    print(f"\n[{os.path.basename(fa)} vs {os.path.basename(fb)}] U={U:,.0f} = {dao:.2f}道 -> 档{tier}")

if __name__ == '__main__':
    main()
