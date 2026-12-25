# -*- coding: utf-8 -*-
"""behavior_read.py — 运动签名→行为类型判读（设计动因：一组变化状态动作信号，可辅助判断放松还是捕食）
输入 tier_calculus 的 json，按签名规则给每段线性对象贴行为候选标签。
规则 v2（2026-12-25 海豹片教训：实拍基线本身在 band3-4，绝对带规则只适用渲染素材；
签名必须相对本片基线读——双层基线制在行为层的形态）：
  base = 全片 piece band 上限的中位数
  爆发动作   : band上限>=base+2 或 |slope|>=3      （捕食/惊起/切镜级突变）
  平移运动   : drift!=0 且 dens<0.6               （游动/走位/船行）
  全场同动   : dens>=0.6                          （运镜平移/环境波动）
  静息/放松  : slope=0 且 band 在 base±1 内 且 dens<0.35 且 drift=0
  周期本能   : 所属同构族成员间隔等距(CV<0.35)     （摆尾/划水/呼吸/水波节律）
  基线微动   : 其余                               （实拍纹理：水光/呼吸/手持抖动）
每标签附验证坐标（该段中点帧），L5 笼子规矩不变：候选≠结论。
用法：python behavior_read.py <tier_calculus.json>
"""
import sys, json, statistics as st

def main():
    j = json.load(open(sys.argv[1], encoding='utf-8'))
    pieces = j['pieces']; fams = j['fams']
    # 族成员间隔等距检测
    periodic_fams = set()
    for fi, f in enumerate(fams):
        ms = f['members']
        if len(ms) >= 3:
            starts = [pieces[m]['a'] for m in ms]
            gaps = [starts[i+1]-starts[i] for i in range(len(starts)-1)]
            if gaps and st.mean(gaps) > 0:
                cv = st.pstdev(gaps)/st.mean(gaps)
                if cv < 0.35: periodic_fams.add(fi)
    fam_of = {}
    for fi, f in enumerate(fams):
        for m in f['members']: fam_of[m] = (fi, f['kind'])

    rows = []
    base = sorted(p['band'][1] for p in pieces)[len(pieces)//2]
    print(f"# 行为判读 · {sys.argv[1].split('/')[-1]}\n\n- 本片基线 band 上限中位数 = {base}")
    for i, p in enumerate(pieces):
        band_span = p['band'][1]-p['band'][0]
        fi_kind = fam_of.get(i)
        if p['band'][1] >= base+2 or abs(p['slope']) >= 3:
            sig = '爆发动作'
        elif p['drift'] != 0 and p['dens'] < 0.6:
            sig = '平移运动'
        elif p['dens'] >= 0.6:
            sig = '全场同动(运镜/环境)'
        elif p['slope'] == 0 and p['band'][1] <= base+1 and p['band'][0] >= base-1 and p['dens'] < 0.35 and p['drift'] == 0:
            sig = '静息/放松'
        elif fi_kind and fi_kind[0] in periodic_fams:
            sig = '周期本能运动'
        else:
            sig = '基线微动'
        mid = (p['a']+p['b'])//2
        rows.append((i, p, sig, mid, fi_kind))

    print(f"\n| 段 | 区间 | 签名判读 | 依据 | 验证坐标 |")
    print("|---|---|---|---|---|")
    for i, p, sig, mid, fk in rows:
        why = []
        why.append(f"band{p['band'][0]}-{p['band'][1]}")
        why.append(f"slope{p['slope']:+d}")
        if p['drift']: why.append(f"drift{p['drift']}")
        why.append(f"dens{p['dens']}")
        if fk: why.append(f"族{fk[0]}{fk[1]}{'·等距' if fk[0] in periodic_fams else ''}")
        print(f"| {i} | {p['a']}-{p['b']}s | **{sig}** | {' '.join(why)} | t≈{mid}s |")
    from collections import Counter
    c = Counter(r[2] for r in rows)
    print("\n## 全片行为谱")
    for k, v in c.most_common():
        print(f"- {k}: {v} 段")

if __name__ == '__main__': main()
