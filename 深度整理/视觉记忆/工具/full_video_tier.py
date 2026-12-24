# -*- coding: utf-8 -*-
"""full_video_tier.py — 整片档位曲线跑读器（全帧对→曲线→分段报告）
用法：python full_video_tier.py <帧目录> [--anchor 3400] --out <报告.md>
输出：逐秒道数表 + 自动分段（安静带/尖峰/高占用段）+ 事件边界候选清单。
"""
import sys, os, glob, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pixel_tier import read_png, TIERS

def pair_U(fa, fb, anchor):
    wa, ha, A = read_png(fa); wb, hb, B = read_png(fb)
    if (wa, ha) != (wb, hb):
        W, H = min(wa, wb), min(ha, hb)
        def rs(px, w, h):
            q=[None]*(W*H)
            for y in range(H):
                sy=min(h-1,int(y*h/H))
                for x in range(W):
                    sx=min(w-1,int(x*w/W)); q[y*W+x]=px[sy*w+sx]
            return q
        A=rs(A,wa,ha); B=rs(B,wb,hb); w,h=W,H
    else: w,h=wa,ha
    P=0; sumd=0.0
    def hue(p):
        r,g,b=p[0]/255,p[1]/255,p[2]/255
        mx,mn=max(r,g,b),min(r,g,b)
        if mx==mn: return -1
        dd=mx-mn
        if mx==r: hh=((g-b)/dd+(6 if g<b else 0))/6
        elif mx==g: hh=((b-r)/dd+2)/6
        else: hh=((r-g)/dd+4)/6
        return hh*360
    for i in range(w*h):
        pa,pb=A[i],B[i]
        la=(pa[0]+pa[1]+pa[2])/3; lb=(pb[0]+pb[1]+pb[2])/3
        dl=abs(la-lb)/255
        h1,h2=hue(pa),hue(pb)
        dh=0
        if h1>=0 and h2>=0:
            dd=abs(h1-h2); dh=min(dd,360-dd)/180
        changed=(abs(la-lb)>8) or (h1>=0 and h2>=0 and min(abs(h1-h2),360-abs(h1-h2))>15)
        if changed:
            P+=1; sumd+=max(dl,dh)
    U=P*(sumd/P if P else 0)
    dao=U/anchor
    tier=0
    for t,hi_ in TIERS:
        if dao<hi_: tier=t; break
    return round(dao,2), tier

def main():
    args = sys.argv[1:]
    src = args[0]
    anchor = float(args[args.index('--anchor')+1]) if '--anchor' in args else 3400.0
    out = args[args.index('--out')+1] if '--out' in args else 'full_curve.md'
    files = sorted(glob.glob(os.path.join(src, '*.png')))
    daos = []; pairs = []
    for i in range(1, len(files)):
        d, t = pair_U(files[i-1], files[i], anchor)
        daos.append(d); pairs.append((files[i-1], files[i]))
        if i % 30 == 0: print(f"  {i}/{len(files)-1} ...", flush=True)
    n = len(daos)
    sd = sorted(daos); med = sd[len(sd)//2]
    # 双通道尖峰判据：绝对线（默认锚下6道，随锚等比）与相对线（中位+5×波动MAD）取大——
    # 静止为主的片子相对MAD≈0，纯相对阈值会把呼吸噪声当事件（锚170案误报98处），必须绝对线兜底
    pool = sorted(abs(daos[i]-daos[i-1]) for i in range(1,n)) if n>1 else [0]
    mad = pool[len(pool)//2] if pool else 0
    spike_th = max(med + 5*max(mad, 0.3), 6.0)   # 绝对线不随锚缩放：道数随锚反比涨，线随锚缩＝双重放大
    hi_th = 50.0*(3400.0/anchor)                  # 高占用线随锚同向放大（170锚→1000）；尖峰线保绝对

    lines = [f"# 整片档位曲线 · {os.path.basename(src)}", "",
             f"- 帧对数 {n}｜中位 {med:.1f} 道｜尖峰阈值 {spike_th:.1f}｜高占用线 {hi_th}",
             f"- Σ道 = {sum(daos):.0f}（全片总占用 ≈ {sum(daos):.0f} 次苹果运动）","",
             "## 逐秒曲线（每行10格，█=高占用 ▲=尖峰 ·=安静）","", "| s | 曲线 |","|---|---|"]
    row=''
    for i,d in enumerate(daos):
        ch = '█' if d>=hi_th else ('▲' if d>=spike_th else ('·' if d<=2 else '−'))
        row += ch
        if (i+1)%10==0 or i==n-1:
            lines.append(f"| {i-9 if i>=9 else 0}-{i} | `{row}` |"); row=''
    # 分段
    segs=[]; cur_type=None; start=0
    def cls(d): return '高' if d>=hi_th else ('峰' if d>=spike_th else ('静' if d<=2 else '动'))
    for i,d in enumerate(daos):
        c=cls(d)
        if c!=cur_type:
            if cur_type is not None: segs.append((cur_type,start,i-1))
            cur_type=c; start=i
    segs.append((cur_type,start,n-1))
    lines += ["", "## 自动分段（事件边界候选）","", "| 类型 | 秒区间 | 长度 | 峰值道数 | 读法 |","|---|---|---|---|---|"]
    MEAN={'静':'持续态节点（无新事件，可压缩成一句"画面稳定"）',
          '动':'低幅活动带（同一事在进行，注记节奏）',
          '峰':'**事件边界候选——此处采关键帧印证（转场/入画/突发）**',
          '高':'高占用段（整幅重写区：快切或换景，逐对记不记过程）'}
    for tp,a,b in segs:
        pk=max(daos[a:b+1])
        lines.append(f"| {tp} | {a}s–{b}s | {b-a+1} | {pk:.1f} | {MEAN[tp]} |")
    spikes=[(i,daos[i]) for i in range(n) if daos[i]>=spike_th and daos[i]<hi_th]
    highs=[(i,daos[i]) for i in range(n) if daos[i]>=hi_th]
    lines += ["", f"## 汇总", f"- 尖峰 {len(spikes)} 处：" + ', '.join(f"{i}s({d:.0f})" for i,d in spikes[:20]),
              f"- 高占用 {len(highs)} 处：" + (', '.join(f"{i}s({d:.0f})" for i,d in highs[:20]) or '无'),
              f"- 段落总数 {len(segs)}（其中 静×{sum(1 for s in segs if s[0]=='静')}、峰×{sum(1 for s in segs if s[0]=='峰')}、高×{sum(1 for s in segs if s[0]=='高')}、动×{sum(1 for s in segs if s[0]=='动')}）"]
    open(out,'w',encoding='utf-8').write('\n'.join(lines))
    json.dump({'daos':daos}, open(os.path.splitext(out)[0]+'.json','w'), ensure_ascii=False)
    print('写入:', out)

if __name__=='__main__': main()
