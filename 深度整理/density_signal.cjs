#!/usr/bin/env node
// density_signal.cjs — 海马体1.1「继续整理」信号器（只读不改旧机制）
// 原理：旧 organize/consult 照常跑；本脚本对成品仓做体检，按佳佳单位(1J)估密度、报稀释比，
//       输出"哪些块还没消化到底"的信号清单，供下一轮整理定向使用。
// 用法: node density_signal.cjs <仓.json> [--ratio 3] [--top 20]
const fs = require('fs');

const file = process.argv[2];
if (!file) { console.log('用法: node density_signal.cjs <仓.json> [--ratio 3] [--top 20]'); process.exit(1); }
const getArg = (name, dft) => { const i = process.argv.indexOf(name); return i > 0 ? Number(process.argv[i + 1]) : dft; };
const RATIO_TH = getArg('--ratio', 3);   // 稀释比阈值：估算D / 已落轴数 ≥ 此值 → 出信号
const TOP = getArg('--top', 20);

// —— 有效词数估算（零模型，纯机械）——
// 中文：去标点/空白后字数 ÷ 1.7（平均词长≈1.7字）；英文单词直接计；数字串计1。
function estDensity(text) {
  const zh = (text.match(/[\u4e00-\u9fff]/g) || []).length;
  const en = (text.match(/[A-Za-z]+/g) || []).length;
  const num = (text.match(/\d+(?:\.\d+)?/g) || []).length;
  return Math.ceil(zh / 1.7) + en + num;
}

const j = JSON.parse(fs.readFileSync(file, 'utf8'));
const items = j.items || {};
const keys = Object.keys(items);
let noCoord = [], diluted = [];
let sumD = 0, sumAxes = 0;

for (const k of keys) {
  const b = items[k];
  const t = (b.text || '').toString();
  const D = estDensity(t);
  const axes = Object.keys(b.coords || {}).length;
  sumD += D; sumAxes += axes;
  if (axes === 0) { noCoord.push([k, D]); continue; }
  const ratio = D / axes;
  if (ratio >= RATIO_TH) diluted.push([k, D, axes, +ratio.toFixed(1), t.replace(/\s+/g, ' ').slice(0, 60)]);
}

diluted.sort((a, b) => b[3] - a[3]);
noCoord.sort((a, b) => b[1] - a[1]);

console.log(`—— 密度信号报告 · ${file.split(/[\\/]/).pop()} ——`);
console.log(`块总数 ${keys.length} | 估算全仓 D=${sumD}J | 已落轴 ${sumAxes} | 全局稀释比 ${(sumD / Math.max(sumAxes, 1)).toFixed(1)}J/轴`);
console.log(`无坐标块: ${noCoord.length}（高D前5）`);
for (const [k, D] of noCoord.slice(0, 5)) console.log(`  [零落位 D=${D}J] ${k}`);
console.log(`\n稀释信号（D/轴 ≥ ${RATIO_TH}，按严重度排，前${TOP}）:`);
for (const [k, D, ax, r, head] of diluted.slice(0, TOP)) console.log(`  [r=${r} D=${D}/轴${ax}] ${k}\n      ${head}`);
const total = noCoord.length + diluted.length;
console.log(`\n信号合计 ${total} / ${keys.length} 块 (${(100 * total / keys.length).toFixed(1)}%) → ${total ? '整理未到底，此为下一轮定向清单' : '密度达标'}。旧机制照常，本表只发信号。`);
