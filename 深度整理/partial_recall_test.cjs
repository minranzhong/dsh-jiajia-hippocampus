// partial_recall_test.cjs — 偏导召回测试（未积分状态）
const fs = require('fs');
const store = process.argv[2];
if (!store) { console.error('用法: node partial_recall_test.cjs <整仓.json> [关键词] [轴]'); process.exit(1); }
const keyword = process.argv[3] || '分类';
const axis = process.argv[4] || 'G1'; // 偏导方向：固定这把尺

const j = JSON.parse(fs.readFileSync(store, 'utf8'));
const items = j.items || {};
const keys = Object.keys(items);
console.log('仓:', store.split('/').pop(), '| 块数:', keys.length);
console.log('偏导测试: 关键词="' + keyword + '" 固定轴=' + axis + '\n');

// 兼容两种仓格式：text字段 或 key即文本
function getText(k) { return items[k].text || k; }

// 关键词命中
const hits = keys.filter(k => getText(k).includes(keyword));
console.log('关键词命中:', hits.length, '块');

// 沿固定轴排序（偏导＝只看这一个方向）
const withAxis = hits
  .filter(k => items[k].coords && items[k].coords[axis])
  .map(k => ({ key: k, val: items[k].coords[axis], text: getText(k).replace(/\s+/g, ' ').slice(0, 120) }))
  .sort((a, b) => b.val[1] - a.val[1]);

console.log('\n沿' + axis + '轴偏导（余弦高→低＝该方向引力强→弱）:');
for (const h of withAxis.slice(0, 5)) {
  console.log('  ' + axis + '=' + JSON.stringify(h.val) + ' | ' + h.key.split('/').pop());
  console.log('    ' + h.text);
  console.log();
}

const noAxis = hits.filter(k => !items[k].coords || !items[k].coords[axis]);
console.log('无' + axis + '坐标（偏导不到）:', noAxis.length, '块');
if (noAxis.length) {
  console.log('  例:', noAxis.slice(0, 3).map(k => k.split('/').pop()).join(', '));
}

// 极限判定：该方向余弦最高的＝最小引力结构（极限记忆）
if (withAxis.length) {
  console.log('\n【极限记忆（该方向引力最强）】');
  console.log('  ' + withAxis[0].key);
  console.log('  ' + withAxis[0].text);
}
