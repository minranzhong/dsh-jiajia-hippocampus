// gradient_discover.cjs — 不给定域，沿所有轴偏导，找最大导数方向（梯度）
const fs = require('fs');
const store = process.argv[2];
const keyword = process.argv[3] || '门禁';
if (!store) { console.log('用法: node gradient_discover.cjs <仓.json> <关键词>'); process.exit(1); }

const j = JSON.parse(fs.readFileSync(store, 'utf8'));
const items = j.items;
const keys = Object.keys(items);
function getText(k) { return (items[k] && items[k].text) || k; }

// 关键词命中
const hits = keys.filter(k => getText(k).includes(keyword));
console.log('关键词"' + keyword + '" 命中:', hits.length, '块\n');

// 收集所有出现过的轴
const allAxes = new Set();
for (const k of hits) {
  const c = items[k].coords || {};
  for (const a of Object.keys(c)) allAxes.add(a);
}

// 沿每根轴求偏导：该轴上命中块的平均余弦（引力强度）＋覆盖率
console.log('【各轴偏导（引力强度＝平均余弦，覆盖＝有该轴坐标的命中块占比）】\n');
const axisScores = [];
for (const axis of [...allAxes].sort()) {
  const withAxis = hits.filter(k => items[k].coords && items[k].coords[axis]);
  if (!withAxis.length) continue;
  const avgCos = withAxis.reduce((s, k) => s + items[k].coords[axis][1], 0) / withAxis.length;
  const coverage = withAxis.length / hits.length;
  // 梯度强度＝余弦×覆盖率（又强又广＝真方向）
  const gradient = avgCos * coverage;
  axisScores.push({ axis, avgCos: +avgCos.toFixed(4), coverage: +(coverage * 100).toFixed(1), n: withAxis.length, gradient: +gradient.toFixed(4) });
}

axisScores.sort((a, b) => b.gradient - a.gradient);
for (const s of axisScores) {
  console.log(`  ${s.axis}: 余弦=${s.avgCos} 覆盖=${s.coverage}% (${s.n}/${hits.length}) 梯度=${s.gradient}`);
}

if (axisScores.length) {
  const best = axisScores[0];
  console.log(`\n【最大导数方向（梯度最强）】${best.axis}`);
  console.log(`  → 极限方向自动发现：不需要提前告诉域，${best.axis}轴引力最强＝该关键词的主要收敛方向`);
  // 取该轴上余弦最高的块＝极限记忆
  const top = hits.filter(k => items[k].coords && items[k].coords[best.axis])
    .sort((a, b) => items[b].coords[best.axis][1] - items[a].coords[best.axis][1])[0];
  console.log(`\n【极限记忆（${best.axis}方向引力最强）】`);
  console.log('  ' + getText(top).replace(/\s+/g, ' ').slice(0, 150));
}
