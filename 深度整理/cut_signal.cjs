#!/usr/bin/env node
/**
 * cut_signal.cjs — 切分信号（能不能切？该先积分还是直接微分？）
 *
 * 逻辑：
 *   D/轴 ≥ 3 → 还能切 → 但先送积分结构（去杂质/累积）→ 积分完了再微分组装
 *   D/轴 < 3 → 已切到位 → 可直接微分组装
 *   无坐标 → 先积分落位 → 再微分
 *
 * 注意事项（项目约定）：
 *   微分前提是先积分。积分本身去杂质，微分没有去杂质动作。
 *   不积分就微分＝切杂质＝白切。
 *
 * 用法：node cut_signal.cjs <仓.json>
 * 输出：每块的信号（该积分/该微分/已到位）
 */
const fs = require('fs');
const file = process.argv[2];
if (!file) { console.log('用法: node cut_signal.cjs <仓.json>'); process.exit(1); }

const j = JSON.parse(fs.readFileSync(file, 'utf8'));
const items = j.items;
const keys = Object.keys(items);

function density(t) {
  const zh = (t.match(/[\u4e00-\u9fff]/g) || []).length;
  const en = (t.match(/[A-Za-z]+/g) || []).length;
  const num = (t.match(/\d+(?:\.\d+)?/g) || []).length;
  return Math.ceil(zh / 1.7) + en + num;
}

const signals = { must_integrate: [], after_integrate: [] };

for (const k of keys) {
  const b = items[k];
  const t = b.text || '';
  const D = density(t);
  const axes = Object.keys(b.coords || {}).length;
  const ratio = axes > 0 ? D / axes : Infinity;

  // ═══ 写死：所有块必须先积分，无例外 ═══
  // 数学严肃性：微分必须是这个积分的微分。跳过积分＝微分没有对应积分＝数学关系不成立。
  signals.must_integrate.push({ address: k, D, axes, ratio: axes > 0 ? +ratio.toFixed(1) : null });
}

console.log(`【切分信号】`);
console.log(`总块: ${keys.length}`);
console.log(`必须先积分: ${signals.must_integrate.length}（全部，无例外）`);
console.log(`\n⚠️ 写死规则：就算 D/轴<3 也必须先积分。微分必须是这个积分的微分。`);
console.log(`⚠️ 积分去杂质＋建立对应关系。跳过积分＝微分无对应＝数学不成立。`);
console.log(`⚠️ 此规则不靠模型记忆，脚本层面强制。`);
console.log(`\n【全部块→先积分结构→积分完了再微分组装】`);
