#!/usr/bin/env node
// fix_coordinates.cjs — 修复134块：算浓度→接上下级→迁移三点坐标
// 定义域＝海马体记忆。按址走，不搜。
const fs = require('fs');
const file = process.argv[2];
if (!file) { console.log('用法: node fix_coordinates.cjs <仓.json> [--out fix.json]'); process.exit(1); }
const outIdx = process.argv.indexOf('--out');
const outFile = outIdx > 0 ? process.argv[outIdx + 1] : null;

const j = JSON.parse(fs.readFileSync(file, 'utf8'));
const items = j.items;
const keys = Object.keys(items);

// ═══ 浓度计算（佳佳计数 D）═══
function density(text) {
  const zh = (text.match(/[\u4e00-\u9fff]/g) || []).length;
  const en = (text.match(/[A-Za-z]+/g) || []).length;
  const num = (text.match(/\d+(?:\.\d+)?/g) || []).length;
  return Math.ceil(zh / 1.7) + en + num;
}
// 原理浓度：公理句数（必须/不可/优先/禁止/真值/铁律）
function principleCount(text) {
  return (text.match(/必须|不可|不得|禁止|优先|真值|铁律|永远|不可变|不可动|先.*才/g) || []).length;
}

// ═══ 分类：高浓度＝原理（吸引子），低浓度＝实例 ═══
const blocks = keys.map(k => {
  const b = items[k];
  const t = b.text || '';
  const D = density(t);
  const pc = principleCount(t);
  const hasCoords = Object.keys(b.coords || {}).length > 0;
  const isPrinciple = pc >= 2; // ≥2条公理句＝原理
  return { key: k, D, pc, hasCoords, isPrinciple, layer: b.layer || '', text: t };
});

const principles = blocks.filter(b => b.isPrinciple);
const instances = blocks.filter(b => !b.isPrinciple);
const unlocatedPrinciples = principles.filter(b => !b.hasCoords);

// ═══ 接上级：找声明或域匹配 ═══
function findParent(block) {
  const t = block.text;
  // 显式声明
  const up = t.match(/上位[权威]*[：:]\s*[`「]?(.{3,50}?)[`」\n>]/);
  if (up) {
    const hint = up[1].replace(/[`「」\s]/g, '').toLowerCase();
    const parent = principles.find(p => p.key !== block.key && p.key.toLowerCase().includes(hint.slice(0, 8)));
    if (parent) return { parent: parent.key, method: '声明', evidence: up[0].slice(0, 50) };
  }
  // 域匹配：找同域高浓度有坐标块
  const domainKw = (t.match(/空间|光影|色彩|造型|解剖|构图|留白|透视|饱和|线稿/g) || []);
  if (domainKw.length) {
    const parent = principles.find(p => p.key !== block.key && p.hasCoords && domainKw.some(kw => p.text.includes(kw)));
    if (parent) return { parent: parent.key, method: '域匹配', evidence: domainKw.join(',') };
  }
  return { parent: null, method: '未找到', evidence: '' };
}

// ═══ 接下级：找低浓度块含本块关键词 ═══
function findChildren(block) {
  const kw = (block.text.match(/[\u4e00-\u9fff]{3,6}/g) || []).filter(w => w.length >= 4).slice(0, 5);
  return instances.filter(inst => kw.some(w => inst.text.includes(w))).slice(0, 5).map(inst => inst.key);
}

// ═══ 修复输出 ═══
const fixes = unlocatedPrinciples.map(b => {
  const { parent, method, evidence } = findParent(b);
  const children = findChildren(b);
  return {
    address: b.key,
    D: b.D,
    principleCount: b.pc,
    // 迁移三点坐标
    source: { file: b.key.replace(/@\d+$/, ''), line: b.key.split('@')[1] || '1', context: b.text.slice(0, 60) },
    computed: { parent, method, evidence, children: children.length },
    destination: { coords: null, status: '待落位', links: parent ? [parent, ...children] : children },
  };
});

// ═══ 报告（人话）═══
let out = '';
out += `【修复报告】\n`;
out += `总块${keys.length} | 原理（浓度≥2）${principles.length} | 实例${instances.length}\n`;
out += `原理无坐标（卡住的）：${unlocatedPrinciples.length}\n\n`;

out += `【卡住的原理（前10）＋上下级修复】\n`;
for (const f of fixes.slice(0, 10)) {
  out += `\n${f.address}\n`;
  out += `  浓度D=${f.D} 公理句=${f.principleCount}\n`;
  out += `  原文: "${f.source.context}"\n`;
  out += `  上级: ${f.computed.parent ? f.computed.parent.split('/').pop() + ' (' + f.computed.method + ')' : '❌未找到'}\n`;
  out += `  下级: ${f.computed.children}块\n`;
  out += `  状态: ${f.computed.parent ? '可落位（有上级）' : '仍卡（需人工策展上级）'}\n`;
}

const fixable = fixes.filter(f => f.computed.parent).length;
out += `\n【统计】可自动修复${fixable}/${fixes.length} | 需人工${fixes.length - fixable}\n`;

if (outFile) {
  fs.writeFileSync(outFile, JSON.stringify(fixes, null, 2), 'utf8');
  console.log('修复数据写入:', outFile);
}
console.log(out);
