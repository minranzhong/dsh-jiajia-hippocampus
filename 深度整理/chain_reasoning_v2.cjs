#!/usr/bin/env node
// chain_reasoning_v2.cjs — 定义域＝海马体记忆，按址走不搜
// 输入：仓.json + 块地址（如 dsh-light-linear-basis-axioms-v1.md@1）
// 无地址时降级为关键词定位（标"搜索模式"，非正式）
const fs = require('fs');
const file = process.argv[2];
const addr = process.argv[3];
if (!file || !addr) { console.log('用法: node chain_reasoning_v2.cjs <仓.json> <块地址或关键词>'); process.exit(1); }

const j = JSON.parse(fs.readFileSync(file, 'utf8'));
const items = j.items;
const keys = Object.keys(items);

// ═══ 定位：按址优先，关键词降级 ═══
let targetKey = null;
let mode = 'address';
// 精确地址匹配
const exact = keys.find(k => k.includes(addr));
if (exact) { targetKey = exact; }
else {
  // 降级：关键词（标搜索模式）
  mode = 'search';
  const hits = keys.filter(k => (items[k].text || '').includes(addr));
  if (!hits.length) { console.log('未找到"' + addr + '"。无坐标无关键词命中＝不可寻址＝当作不存在。'); process.exit(1); }
  targetKey = hits.find(k => /公理|不可动|优先|铁律/.test(items[k].text)) || hits[0];
}

const block = items[targetKey];
const text = block.text || '';
const coords = block.coords || {};
const hasCoords = Object.keys(coords).length > 0;
const links = (block.links || []).filter(l => l.kind !== 'same_source');

// ═══ ① 尺子 ═══
const LIMIT_LABEL = '绘画公理全集';

// ═══ ② 极限：从本块提取最小引力结构 ═══
const constraints = text.split(/[。\n]/)
  .filter(s => /必须|不可|优先|不得|永远|真值|先.*才|没有.*就没有/.test(s) && s.length > 10 && !/不是豁免|不是.*例外/.test(s))
  .map(s => s.replace(/[*#>\-|]/g, '').replace(/\s+/g, ' ').trim().slice(0, 100));

// ═══ ③ 左右：沿坐标/links找同域块，双侧验证 ═══
// 找同文件其他块（同尺）＋ links指向的块
const sameFile = keys.filter(k => k !== targetKey && k.replace(/@\d+$/, '') === targetKey.replace(/@\d+$/, ''));
const linkedKeys = links.map(l => keys.find(k => k.includes(l.to))).filter(Boolean);
const neighbors = [...new Set([...sameFile, ...linkedKeys])];

// ═══ ④ 导数：从本块约束推变化率（域自适应）═══
const isLight = /光源|光影|基座.*光|明暗|曝光/.test(text);
const isAnatomy = /解剖|造型|头身|重心|骨架/.test(text);
const isColor = /色不碍墨|饱和|矿物色/.test(text);
const isSpace = /留白|计白|构图/.test(text);

let derivs = [];
if (isLight) {
  derivs = [
    { axis: '主光方向', rate: 0, boundary: '必须先确立光源基座', type: 4 },
    { axis: '光效风格', rate: 0.6, boundary: '明暗交界线不可消失', type: 2 },
    { axis: '曝光辉光', rate: 0.3, boundary: 'RGB不触1.0，辉光不蚀线稿', type: 6 },
  ];
} else if (isAnatomy) {
  derivs = [
    { axis: '骨架比例', rate: 0, boundary: '解剖真值不可豁免', type: 4 },
    { axis: '光效表现', rate: 0.5, boundary: '主光必须明确', type: 2 },
  ];
} else if (isColor) {
  derivs = [
    { axis: '墨骨色基', rate: 0, boundary: '色不碍墨', type: 4 },
    { axis: '饱和风格', rate: 0.7, boundary: '唯一饱和锚点', type: 2 },
  ];
} else if (isSpace) {
  derivs = [
    { axis: '留白骨架', rate: 0, boundary: '计白当黑，留白20-55%', type: 4 },
    { axis: '细节密度', rate: 0.3, boundary: '视线有歇脚处', type: 6 },
  ];
} else {
  derivs = [{ axis: '核心约束', rate: 0, boundary: constraints[0] || addr, type: 4 }];
}
const overallRate = derivs.filter(d => d.rate > 0).reduce((s, d) => s + d.rate, 0) / Math.max(derivs.filter(d => d.rate > 0).length, 1);

// ═══ ⑤⑥⑦ 链式/微分/积分：沿neighbors展开 ═══
const chainEvidence = neighbors.slice(0, 5).map(k => ({
  addr: k,
  coords: items[k].coords || {},
  hasCoords: Object.keys(items[k].coords || {}).length > 0,
  head: (items[k].text || '').replace(/\s+/g, ' ').slice(0, 60)
}));

// ═══ ⑧ 余项 ═══
const unlocated = !hasCoords;
const noLinks = links.length === 0;

// ═══ 输出（人话＋地址）═══
let out = '';
out += `【地址】${targetKey}\n`;
out += `【模式】${mode === 'address' ? '按址寻址 ✓' : '⚠️ 搜索降级（非正式，需补坐标）'}\n`;
out += `【坐标】${hasCoords ? JSON.stringify(coords) : '空（未定位，134块之一）'}\n`;
out += `【语义边】${links.length ? links.map(l => l.to).join(', ') : '无（仅same_source）'}\n\n`;

out += `【公理】${constraints[0] || text.slice(0, 80)}\n`;
out += `不管什么风格，这条没得商量。\n\n`;

out += `【能动/不能动】\n`;
for (const d of derivs) {
  out += d.rate === 0
    ? `${d.axis}——不动。${d.boundary}。权级${d.type}。\n`
    : `${d.axis}——放${Math.round(d.rate * 100)}%。但${d.boundary}。权级${d.type}。\n`;
}
out += `\n【一句话】${derivs.filter(d=>d.rate===0).map(d=>d.axis).join('和')}不许动，${derivs.filter(d=>d.rate>0).map(d=>d.axis).join('和')}放${Math.round(overallRate*100)}%，边界不能丢。\n\n`;

out += `【链式证据（同域邻块）】\n`;
if (chainEvidence.length) {
  for (const e of chainEvidence) out += `- ${e.addr} ${e.hasCoords ? '有坐标' : '⚠️无坐标'} | ${e.head}\n`;
} else {
  out += `无邻块可展开（links为空，链断）。\n`;
}

out += `\n【溯源判定】\n`;
out += unlocated ? '❌ 本块无坐标＝不能瞬间定位＝脚本没写好。需补坐标。\n' : '✓ 本块有坐标，可按址寻回。\n';
out += noLinks ? '❌ 无语义边＝链式展开断＝需补跨块links。\n' : '✓ 有语义边，可沿链走。\n';
out += mode === 'search' ? '❌ 本次是搜索降级，不是按址走。正式使用需先有坐标地址。\n' : '';

console.log(out);
