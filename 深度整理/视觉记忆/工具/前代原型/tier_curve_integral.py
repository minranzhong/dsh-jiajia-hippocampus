# -*- coding: utf-8 -*-
"""tier_curve_integral.py — 档位曲线积分校验器（实验版）
用法：python tier_curve_integral.py <图片目录或列表文件> [--glob pat] [--anchor 3400] [--out r.md]
流程：按名排序的图片序列 → 相邻两图算U折档 → 得档位序列 →
      对序列做离散积分/差分 → 输出"变化逻辑结构"（段落、爬升、平台、尖峰、震荡、乱跳）
不调用语义模型——只看结构形状对不对。
依赖：pixel_tier.py 同目录。
"""
import sys, os, glob, math, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))  # v1.2 整理后 pixel_tier 在上级工具/
from pixel_tier import read_png, TIERS, TIER_MEANING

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
    for i in range(w*h):
        pa,pb=A[i],B[i]
        la=(pa[0]+pa[1]+pa[2])/3; lb=(pb[0]+pb[1]+pb[2])/3
        dl=abs(la-lb)/255
        def hue(p):
            r,g,b=p[0]/255,p[1]/255,p[2]/255
            mx,mn=max(r,g,b),min(r,g,b)
            if mx==mn: return -1
            dd=mx-mn
            if mx==r: hh=((g-b)/dd+(6 if g<b else 0))/6
            elif mx==g: hh=((b-r)/dd+2)/6
            else: hh=((r-g)/dd+4)/6
            return hh*360
        h1,h2=hue(pa),hue(pb); dh=0
        if h1>=0 and h2>=0:
            dd=abs(h1-h2); dh=min(dd,360-dd)/180
        changed=(abs(la-lb)>8) or (h1>=0 and h2>=0 and min(abs(h1-h2),360-abs(h1-h2))>15)
        if changed:
            P+=1; sumd+=max(dl,dh)
    U=P*(sumd/P if P else 0)
    dao=U/anchor
    tier=0
    for t,hi in TIERS:
        if dao<hi: tier=t; break
    return round(dao,2), tier

def analyze(seq_dao, seq_tier):
    """对序列做结构分析——**用道数（连续量）做形状分析，档位只作显示**。
    教训（实验A/B同形案）：0-5整数档在跨场景时全饱和成5，差分全0＝假平台。
    占用信息在道数里，不在封顶档位里。"""
    n=len(seq_dao)
    d1=[round(seq_dao[i]-seq_dao[i-1],1) for i in range(1,n)]     # 一阶（导数）
    d2=[round(d1[i]-d1[i-1],1) for i in range(1,len(d1))]         # 二阶（曲率）
    # 相对波动尺度：用中位数绝对偏差归一后再谈"陡/平"
    ad=sorted(abs(x) for x in d1); mad=ad[len(ad)//2] if ad else 0
    eps=max(mad*0.5, 1.0)   # 死区：|Δ|<eps 视为平
    segs=[]; cur={'type':'平','len':1,'start':0}
    for i,v in enumerate(d1):
        t='升' if v>eps else ('降' if v<-eps else '平')
        if t==cur['type']: cur['len']+=1
        else: segs.append(cur); cur={'type':t,'len':1,'start':i}
    segs.append(cur)
    feats={
        '单调爬升': any(s['type']=='升' and s['len']>=2 for s in segs),
        '单调回落': any(s['type']=='降' and s['len']>=2 for s in segs),
        '平台段':   any(s['type']=='平' and s['len']>=2 for s in segs),
        '孤立尖峰': any(i>0 and i<n-1 and seq_dao[i]-seq_dao[i-1]>2*eps and seq_dao[i]-seq_dao[i+1]>2*eps for i in range(1,n-1)),
        '高频震荡': sum(1 for i in range(1,len(d1)) if d1[i]*d1[i-1]<0 and abs(d1[i])>eps and abs(d1[i-1])>eps) >= max(2,(n-2)//3),
    }
    flips=sum(1 for i in range(1,len(d1)) if d1[i]*d1[i-1]<0 and abs(d1[i])>eps and abs(d1[i-1])>eps)
    chaos=flips/max(1,len(d1))
    total=sum(seq_dao)
    return d1,d2,segs,feats,round(chaos,2),round(total,1)

def main():
    args=sys.argv[1:]
    if not args: print(__doc__); sys.exit(1)
    src=args[0]
    anchor=float(args[args.index('--anchor')+1]) if '--anchor' in args else 3400.0
    out=args[args.index('--out')+1] if '--out' in args else None
    pat=args[args.index('--glob')+1] if '--glob' in args else '*.png'
    if os.path.isdir(src): files=sorted(glob.glob(os.path.join(src,pat)))
    else: files=[l.strip() for l in open(src,encoding='utf-8') if l.strip()]
    if len(files)<2: print('图片不足2张'); sys.exit(1)
    daos=[]; tiers=[]
    for i in range(1,len(files)):
        d,t=pair_U(files[i-1],files[i],anchor)
        daos.append(d); tiers.append(t)
        print(f"  {os.path.basename(files[i-1])[:28]} → {os.path.basename(files[i])[:28]} : {d}道 档{t}")
    d1,d2,segs,feats,chaos,total=analyze(daos,tiers)
    ad=sorted(abs(x) for x in d1); mad=ad[len(ad)//2] if ad else 0
    eps=max(mad*0.5, 1.0)   # 与 analyze 内同一死区，供报告展示
    sd=sorted(daos); median_level=sd[len(sd)//2] if sd else 0
    R=[f"# 档位曲线积分校验 · {os.path.basename(src.rstrip('/\\\\'))}",
       f"\n## 原始读数",
       f"- 序列({'/'.join(os.path.basename(f)[:12] for f in files)})",
       f"- 道数: {daos}（形状分析用此连续量；档位饱和时会失真）",
       f"- 档位(显示): {tiers}",
       f"\n## 一阶差分（变化之变化＝导数，死区±{eps:g}道）\n- Δ道: {d1}",
       f"\n## 二阶差分（曲率）\n- ΔΔ档: {d2}",
       f"\n## 积分（事件总量）\n- Σ道 = {total} ≈ 整段相当于 {total:.0f} 次苹果运动",
       f"\n## 结构形状\n- 分段: " + ' | '.join(f"{s['type']}×{s['len']}" for s in segs),
       "- 特征命中: " + ('、'.join(k for k,v in feats.items() if v) or '无明显形状（过短）'),
       f"- 乱跳度(符号翻转密度): {chaos} {'← 高＝崩坏/事故嫌疑' if chaos>0.6 else '← 有段落感＝正常事件结构'}",
       "\n## 校验结论（只看结构，不看图）"]
    if len(files)<4:
        R.append("- ? 样本太短（<4图），形状不可判——本校验器需要连续流才有效")
    elif chaos>0.6 and feats['高频震荡']:
        R.append("- ✗ 乱跳无段落：变化逻辑不自洽——这批图之间没有连续的'事'在发生（不同场景硬拼/生成崩坏的特征）")
    else:
        # 主判据：绝对水位（持续整幅重写＝不是同一件事）
        hi = median_level >= 50   # ≥50道≈档4-5水位（画面大半换）
        # 低带判定：中位本身已在安静区（≤2道）时，"极差比"分母小会虚高——
        # 不能用比值否决平台（F/G案：全序列0.2~1道仍是标准持续态），改看绝对带宽
        if hi:
            R.append(f"- ✗ 高占用带（中位 {median_level:.0f} 道，全程≥档4水位）：每一对都是近乎整幅的重写——相邻图不是同一件事的延续。若这是'视频'，它只有两种可能：真·快切混剪（每对=转场，逐对记事件不记过程）或无关素材硬拼（应拒收）。**中段不可压缩**。")
        elif median_level <= 2 and (max(daos)-min(daos)) <= 2*max(median_level,0.5):
            R.append(f"- ✓ 安静平台带（中位 {median_level:.1f} 道，绝对带宽 {round(max(daos)-min(daos),1)} 道）＝同一件事持续进行（或近静止）——积分结构成立，中段压缩成持续态节点：'第a~b段无新事件'")
        elif abs(max(daos)-min(daos))/max(median_level,1) < 0.5 and not feats['孤立尖峰']:
            R.append(f"- ✓ 中幅平稳带（极差/中位={round(abs(max(daos)-min(daos))/max(median_level,1),2)}）＝活动强度稳定的一件事进行中——可压缩，注记节奏")
        elif feats['孤立尖峰']:
            R.append("- △ 存在孤立尖峰：该处要么真转场要么丢帧，需在尖峰位置采关键帧印证")
        else:
            R.append(f"- ○ 有起伏未失控（乱跳度{chaos}、极差比{round(abs(max(daos)-min(daos))/max(median_level,1),2)}）：多事件交替或轻度漂移，逐段处理")
    txt='\n'.join(R)
    if out: open(out,'w',encoding='utf-8').write(txt); print('写入:',out)
    print('\n'+txt)

if __name__=='__main__': main()
