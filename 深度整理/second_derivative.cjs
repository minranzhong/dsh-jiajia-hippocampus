#!/usr/bin/env node
/**
 * second_derivative.cjs — 二阶导稳定性验证
 *
 * 原理：变化率稳定（二阶导≈0）＝单链也是推演过的真原理。
 * 尺子：1佳佳单位(1J)＝最低变化率标准。
 * ＝1J稳定＝底层原理；＞1J＝原理在实践中；二阶导≠0＝不稳定/未推演。
 *
 * 用法：node second_derivative.cjs <仓.json> [关键词]
 * 沿关键词命中块的坐标轴排序形成链，算链上ΔD和ΔΔD。
 */
const fs = require('fs');
const file = process.argv[2];
const keyword = process.argv[3] || '';
if (!file) { console.log('用法: node second_derivative.cjs <仓.json> [关键词]'); process.exit(1); }

const j = JSON.parse(fs.readFileSync(file, 'utf8'));
const items = j.items;
const keys = Object.keys(items);
function getText(k) { return (items[k] && items[k].text) || k; }
function density(t) {
  const zh = (t.match(/[\u4e00-\u9fff]/g) || []).length;
  const en = (t.match(/[A-Za-z]+/g) || []).length;
  const num = (t.match(/\d+(?:\.\d+)?/g) || []).length;
  return Math.ceil(zh / 1.7) + en + num;
}

// 取链：有关键词→命中块按某轴排序；无关键词→取同文件块序列
let chain;
if (keyword) {
  const hits = keys.filter(k => getText(k).includes(keyword));
  // 按第一可用轴排序形成链
  const axis = 'G1';
  chain = hits.filter(k => items[k].coords && items[k].coords[axis])
    .sort((a, b) => (items[a].coords[axis][0] - items[b].coords[axis][0]) || (items[a].coords[axis][1] - items[b].coords[axis][1]));
  if (chain.length < 3) {
    // 不够就按密度排
    chain = hits.sort((a, b) => density(getText(a)) - density(getText(b)));
  }
} else {
  // 取最大文件的块序列
  const files = {};
  for (const k of keys) { const f = k.replace(/@\d+$/, ''); files[f] = (files[f] || 0) + 1; }
  const biggest = Object.entries(files).sort((a, b) => b[1] - a[1])[0][0];
  chain = keys.filter(k => k.startsWith(biggest + '@')).sort((a, b) => {
    const na = parseInt(a.split('@')[1] || '0'), nb = parseInt(b.split('@')[1] || '0');
    return na - nb;
  });
}

if (chain.length < 3) { console.log('链太短（<3块），无法算二阶导。命中:', chain.length); process.exit(0); }

// 算每块密度
const Ds = chain.map(k => density(getText(k)));

// 一阶导：ΔD（相邻块密度差）
const d1 = [];
for (let i = 1; i < Ds.length; i++) d1.push(Ds[i] - Ds[i - 1]);

// 二阶导：ΔΔD（一阶导的变化）
const d2 = [];
for (let i = 1; i < d1.length; i++) d2.push(d1[i] - d1[i - 1]);

// 统计
const avgD1 = d1.reduce((s, v) => s + v, 0) / d1.length;
const avgD2 = d2.length ? d2.reduce((s, v) => s + v, 0) / d2.length : 0;
const stdD1 = Math.sqrt(d1.reduce((s, v) => s + (v - avgD1) ** 2, 0) / d1.length);
const stdD2 = d2.length ? Math.sqrt(d2.reduce((s, v) => s + (v - avgD2) ** 2, 0) / d2.length) : 0;

// 判定：二阶导标准差＜1J＝稳定
const STABLE_THRESHOLD = 1; // 1佳佳单位
const stable = stdD2 < STABLE_THRESHOLD;
const level = Math.abs(avgD1) <= 1 ? '＝1J（底层原理）' : Math.abs(avgD1) > 1 ? '＞1J（原理实践中）' : '＜1J（衰减/余项）';

console.log(`【二阶导稳定性验证】`);
console.log(`仓: ${file.split(/[\\/]/).pop()} | 关键词: "${keyword || '(最大文件链)'}"`);
console.log(`链长: ${chain.length}块\n`);
console.log(`一阶导 ΔD: 均值=${avgD1.toFixed(2)}J 标准差=${stdD1.toFixed(2)}J`);
console.log(`二阶导 ΔΔD: 均值=${avgD2.toFixed(2)}J 标准差=${stdD2.toFixed(2)}J`);
console.log(`\n【判定】`);
console.log(`变化率级别: ${level}`);
console.log(`二阶导稳定性: ${stable ? '✓ 稳定（std＜1J）＝推演过的原理链' : '✗ 不稳定（std≥1J）＝未推演/噪声/需继续积分'}`);
console.log(`\n【链上密度序列（前10）】`);
for (let i = 0; i < Math.min(10, chain.length); i++) {
  const d1v = i > 0 ? d1[i - 1] : '-';
  const d2v = i > 1 ? d2[i - 2] : '-';
  console.log(`  ${chain[i].split('/').pop().slice(0, 30)} D=${Ds[i]} ΔD=${d1v} ΔΔD=${d2v}`);
}
