# -*- coding: utf-8 -*-
"""text_track.py — 字幕/文字动态追踪器（OCR 接入档位体系）
设计目标："加入 OCR：动态追踪到了目标/字体就能输出。"
原则：OCR 不逐帧烧——由档位触发（凝视点/活动带才跑），结果按五层原子落条目：
  L1 载体层＝文字框坐标＋内容＋置信；L2/L3＝同位置文本随时间的演变（新行出现/整行更换）；
  L4 语境层＝对齐场景边界；L5＝语义候选（旁白？标题？水印？）交下游。
用法：python text_track.py <帧列表...> [--anchor-y 0.75]   # anchor-y以下视为字幕带
"""
import sys, os, json
from rapidocr_onnxruntime import RapidOCR

def main():
    args = sys.argv[1:]
    frames = [a for a in args if not a.startswith('--')]
    ay = float(args[args.index('--anchor-y')+1]) if '--anchor-y' in args else 0.75
    ocr = RapidOCR()
    out_rows = []
    prev_texts = {}
    for f in frames:
        h_est = None
        res, _ = ocr(f)
        items = []
        for r in (res or []):
            box, txt, conf = r[0], r[1], float(r[2])
            ys = [p[1] for p in box]
            h = max(ys)  # 粗判需要帧高，这里用相对位置：y中心占比由调用方给图尺寸
            items.append({'t': txt, 'c': round(conf, 2), 'yc': sum(ys)/len(ys)})
        base = max((it['yc'] for it in items), default=1)
        for it in items:
            rel = it['yc'] / base if base else 0
            zone = '字幕带' if rel >= ay else ('角标/水印' if it['yc'] < 60 else '画面内文字')
            out_rows.append({'frame': os.path.basename(f), 'text': it['t'], 'conf': it['c'],
                             'y_rel': round(rel, 2), 'zone': zone})
    for r in out_rows:
        print(f"[{r['frame']}] {r['zone']} y={r['y_rel']} ({r['conf']}) 「{r['text']}」")
    jf = os.path.splitext(frames[-1])[0] + '_ocr.json'
    json.dump(out_rows, open(jf, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('写入:', jf)

if __name__ == '__main__': main()
