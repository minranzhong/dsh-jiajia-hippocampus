# -*- coding: utf-8 -*-
"""structure_memory.py — 积分结构→海马体记忆仓（让结构辅助佳佳看视频）
闭环设计：
  ① 全片逐秒占用积分 → 自适应基线定档 → 事件分段（起落回溯）
  ② 每个事件压成五层原子条目（L1-L4测量必填，L5候选笼）
  ③ 输出 organize 可吃的 jsonl ＋ 标准仓 —— 海马体负责整理与寻址
  ④ --plan 模式：读回仓，按"信息增益"排出凝视预算表（结构替佳佳决定先看哪）
用法：python structure_memory.py build <帧目录> --name 标签 --out 仓.json
      python structure_memory.py plan  <仓.json> [--budget 6]
"""
import sys, os, glob, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pixel_tier import read_png

TIER_EDGES = [0.5, 2, 6, 20, 50]
def dao2tier(d):
    t = 0
    for i, e in enumerate(TIER_EDGES):
        if d >= e: t = i + 1
    return t

def build(src, name, anchor=170.0):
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
            while len(cache) > 8: del cache[min(cache)]
        return v
    def dao(a, b):
        A = get(a); B = get(b)
        P = 0; sumd = 0.0
        for y in range(h):
            row = y*w
            for x in range(w):
                pa = A[row+x]; pb = B[row+x]
                la = (pa[0]+pa[1]+pa[2])/3; lb = (pb[0]+pb[1]+pb[2])/3
                d = abs(la-lb)
                if d > 8: P += 1; sumd += d/255
        return P*(sumd/P if P else 0)/anchor

    print(f"[积分] {n} 帧逐秒计算中…", flush=True)
    seq = [(t, round(dao(t, t+1), 1)) for t in range(n-1)]
    vs = [v for _, v in seq]
    med = sorted(vs)[len(vs)//2]
    ad = sorted(abs(vs[i]-vs[i-1]) for i in range(1, len(vs))); mad = ad[len(ad)//2] if ad else 1
    th = max(med + 3*mad, med*2.2, 40)   # 双层基线制：绝对/相对取大

    # 起落回溯分段（事件＝一次完整跃迁；连续静帧归并为持续态节点）
    events = []; i = 0
    while i < len(seq):
        t, v = seq[i]
        if v < th:
            j = i
            while j < len(seq) and seq[j][1] < th: j += 1
            events.append({'kind': '持续', 'span': [i, j], 'peak': max(x[1] for x in seq[i:j]) if j>i else 0})
            i = j
        else:
            j = i; last_hi = i
            while j < len(seq):
                if seq[j][1] >= th: last_hi = j
                elif j - last_hi >= 2: break
                j += 1
            seg = seq[i:min(j, len(seq))]
            pk = max(x[1] for x in seg)
            pkt = seg[[x[1] for x in seg].index(pk)][0]
            shape = '爬升' if any(x[1] < pk*0.6 for x in seg[:max(1,len(seg)//2)]) else '尖峰'
            events.append({'kind': shape, 'span': [i, min(j, len(seq))], 'peak': pk, 'peak_t': pkt})
            i = max(j, last_hi+1)

    # 五层原子条目
    atoms = []
    for k, ev in enumerate(events):
        a, b = ev['span']
        dur = b - a
        tier = dao2tier(ev['peak'])
        if ev['kind'] == '持续':
            line = f"[{a}-{b}s] 画面状态保持（变化峰值{ev['peak']}道=档{tier}），持续{dur}秒无新事件"
        else:
            line = (f"[{a}-{b}s] 发生一次{ev['kind']}型事件：峰值{ev['peak']}道=档{tier}"
                    f"（档级含义={'一个小东西动了一下' if tier==1 else '明确的事在发生' if tier==2 else '场面级变化' if tier==3 else '画面大半换了' if tier==4 else '整幅重写'}），"
                    f"顶点在{ev.get('peak_t', a)}s")
        atoms.append({'id': k, 'text': line, 'ev': ev, 'tier': tier})
    store = {'name': name, 'frames': n, 'baseline_med': round(med,1), 'trigger_th': round(th,1),
             'events': [{**e} for e in events],
             'atoms': [{'id': x['id'], 'text': x['text'], 'tier': x['tier'],
                        'peak_t': x['ev'].get('peak_t', x['ev']['span'][0]),
                        'span': x['ev']['span']} for x in atoms]}
    return store

def plan(store, budget=6):
    """结构替佳佳排凝视：信息增益排序＝档级×是否孤立(前后反差)×离上一凝视距离"""
    atoms = store['atoms']
    scored = []
    last_pick = -999
    order = sorted(atoms, key=lambda x: -(x['tier']))
    picked = []
    for at in order:
        if len(picked) >= budget: break
        gap = at['peak_t'] - last_pick
        if gap < 8 and picked: continue          # 太近的合并（人眼注视间距）
        if at['tier'] == 0 and len(picked) >= 2: continue  # 持续段不占预算
        picked.append(at); last_pick = at['peak_t']
    picked.sort(key=lambda x: x['peak_t'])
    return picked

def main():
    mode = sys.argv[1]
    if mode == 'build':
        src = sys.argv[2]
        name = sys.argv[sys.argv.index('--name')+1] if '--name' in sys.argv else os.path.basename(src)
        out = sys.argv[sys.argv.index('--out')+1] if '--out' in sys.argv else 'store.json'
        st = build(src, name)
        json.dump(st, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        # 同时出 organize 可吃 jsonl
        jl = out.rsplit('.', 1)[0] + '.jsonl'
        with open(jl, 'w', encoding='utf-8') as f:
            for at in st['atoms']:
                f.write(json.dumps({'type': 'user/message', 'data': {'content': [{'type': 'text', 'text': at['text']}]}}, ensure_ascii=False) + '\n')
        print(f"[完成] 事件{len(st['events'])}个 基线{st['baseline_med']} 触发线{st['trigger_th']}")
        print(f"  仓: {out}\n  入仓料: {jl}")
    elif mode == 'plan':
        st = json.load(open(sys.argv[2], encoding='utf-8'))
        budget = int(sys.argv[sys.argv.index('--budget')+1]) if '--budget' in sys.argv else 6
        picks = plan(st, budget)
        print(f"# 结构代排的凝视计划 · {st['name']}（预算{budget}次）")
        print(f"基线中位{st['baseline_med']}道 → 触发线{st['trigger_th']}道\n")
        for i, at in enumerate(picks):
            print(f"{i+1}. t≈{at['peak_t']}s ｜ {at['text']}")
        rest = [a for a in st['atoms'] if a not in picks]
        print(f"\n未列入预算的 {len(rest)} 段：由海马体持文本条目兜底（需要时再回查，不看图）")

if __name__ == '__main__': main()
