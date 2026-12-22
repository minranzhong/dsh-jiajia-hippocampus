#!/usr/bin/env node
// chain_gate.cjs — 视觉推理链路门禁（海马体1.1 · 尺子表见 链路校验器_海马体1.1.md）
// 用法: node chain_gate.cjs <链路文件>   或  cat 链路.txt | node chain_gate.cjs
const fs = require('fs');

// 七环关键词（任一命中算该环在场；小写匹配）
const CHAINS = [
  ['1 物理原点L1', ['l1', 'base', '重心', '轴线', '关节', '脊柱', '骨架', '结构']],
  ['2 生物演化L2', ['l2', 'fill', 'sss', 'heme', '血红素', '质量守恒', '软组织', '肌肉']],
  ['3 流体秩序L3', ['l3', 'decor', '褶皱', '螺旋', '力矩', '布料', '垂坠']],
  ['4 深度光影L4', ['l4', 'atmos', '光源', '照度', '逆光', '轮廓光', '投影', '阴影']],
  ['5 灵魂涌现L5', ['l5', 'soul', '情绪', '意志', '叙事', '心理', '凝视']],
  ['6 商业钩子',   ['最亮', '锚点', '冷暖', '第一眼', '钩子', '裁掉', '饱和']],
  ['7 消化声明',   ['交给模型', '内化', '低权', '高权', '精炼标识', 'id 007', '强控']],
];
// 空形容词（出现即记反模式，视同所在环缺失）
const EMPTY_WORDS = ['高级感', '精美', '氛围好', '有质感', '很惊艳', '大气', '上档次'];
// 独裁权重残留（V2.4 已撤回的旧矩阵数值）
const DICTATORIAL = ['l1[:：\s]*1\.35', 'l2[:：\s]*1\.25', '1\.35.*骨架稳定'];

let text = '';
if (process.argv[2]) text = fs.readFileSync(process.argv[2], 'utf8');
else text = fs.readFileSync(0, 'utf8');
const low = text.toLowerCase();
if (!text.trim()) { console.log('REJECT: 空输入。用法: node chain_gate.cjs <链路文件>'); process.exit(1); }

const missing = [], empties = [], dictator = [];
for (const [name, kws] of CHAINS) if (!kws.some(k => low.includes(k))) missing.push(name);
for (const w of EMPTY_WORDS) if (low.includes(w)) empties.push(w);
for (const p of DICTATORIAL) if (new RegExp(p).test(low)) dictator.push(p);

console.log('—— 链路门禁判词 ——');
console.log('在场环数:', CHAINS.length - missing.length, '/', CHAINS.length);
if (missing.length) console.log('缺环:', missing.join('、'));
if (empties.length) console.log('空形容词(视同缺环):', empties.join('、'));
if (dictator.length) console.log('独裁权重残留:', dictator.join('、'));
const fail = missing.length || empties.length || dictator.length;
console.log(fail ? 'REJECT → 按上方逐条补写重跑' : 'PASS → 可提交生成，出图后按七环逐环比对');
process.exit(fail ? 1 : 0);
