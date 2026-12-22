#!/usr/bin/env node
/**
 * to_standard_store.cjs — 单向格式转换器
 * organize输出(rows/cores) 或 临时向量库(entries) → 标准仓格式(items+schema)
 * 单向：只读源→输出新文件，永不改源文件元数据。
 * 标准仓格式＝consult/indefinite_integral_structure/density_signal 统一读取格式。
 *
 * 用法：node to_standard_store.cjs <organize输出.json> [--out standard.json]
 */
const fs = require('fs');
const file = process.argv[2];
if (!file) { console.log('用法: node to_standard_store.cjs <源.json> [--out out.json]'); process.exit(1); }
const outIdx = process.argv.indexOf('--out');
const outFile = outIdx > 0 ? process.argv[outIdx + 1] : file.replace('.json', '_standard.json');

const j = JSON.parse(fs.readFileSync(file, 'utf8'));
const items = {};

// 格式1：organize输出（rows/cores）
if (j.cores && Array.isArray(j.cores)) {
  for (const c of j.cores) {
    const id = c.text ? c.text.slice(0, 40).replace(/\s+/g, '_') : 'core_' + c.rid;
    items[id] = {
      text: c.text || '',
      coords: c.coords || {},
      layer: c.kind || c.reality || '',
      links: [],
      source: { rid: c.rid, turn: c.turn, who: c.who },
      status: c.status || '未审',
      cov: c.cov || 0,
      land: c.land || null,
    };
  }
}
// 格式2：临时向量库（entries）
else if (j.entries && Array.isArray(j.entries)) {
  for (let i = 0; i < j.entries.length; i++) {
    const e = j.entries[i];
    const id = 'entry_' + i;
    items[id] = {
      text: e.text || '',
      coords: e.coords || {},
      layer: e.disp || '',
      links: [],
      vec: e.vec || null,
      source: { turn: e.turn, who: e.who, rid: e.rid },
    };
  }
}
// 格式3：已经是标准仓（items）→直通
else if (j.items) {
  Object.assign(items, j.items);
}
else {
  console.log('无法识别的格式。支持：cores/entries/items');
  process.exit(1);
}

const standard = {
  schema: 'hippo1-standard-store/1.0',
  engine: j.engine || 'converted',
  source_file: file,
  conversion: 'one-way (source untouched)',
  items,
};

fs.writeFileSync(outFile, JSON.stringify(standard, null, 2), 'utf8');
console.log(`转换完成：${Object.keys(items).length} 条 → ${outFile}`);
console.log('格式：hippo1-standard-store/1.0（consult/脚本统一读取）');
console.log('单向：源文件未修改');
