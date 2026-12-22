#!/usr/bin/env node
/**
 * deep_organize.cjs — 深度整理功能（统一入口）
 *
 * 用法：
 *   node deep_organize.cjs <仓.json>              # 标准模式：密度体检
 *   node deep_organize.cjs <仓.json> --quality high  # 高质量：结构识别→完整性验证→质量印证
 *
 * 调用方式（其他开发者）：
 *   const { deepOrganize } = require('./deep_organize.cjs');
 *   const report = deepOrganize('/path/to/store.json', { quality: 'high' });
 *
 * 高质量模式流程：
 *   1. 结构识别（偏导）：识别原理/实例、上下级、声明边
 *   2. 完整性验证：原理是否全落位？上下级是否接上？浓度是否匹配？
 *   3. 质量印证：结构体量 vs 实际落位体量，缺口在哪
 *
 * 定义域＝海马体记忆。输出＝人话＋数据。
 */
const fs = require('fs');
const path = require('path');

function deepOrganize(storePath, opts = {}) {
  const quality = opts.quality || 'standard';
  const j = JSON.parse(fs.readFileSync(storePath, 'utf8'));
  const items = j.items;
  const keys = Object.keys(items);

  // ═══ 通用：密度计算 ═══
  function density(t) {
    const zh = (t.match(/[\u4e00-\u9fff]/g) || []).length;
    const en = (t.match(/[A-Za-z]+/g) || []).length;
    const num = (t.match(/\d+(?:\.\d+)?/g) || []).length;
    return Math.ceil(zh / 1.7) + en + num;
  }
  function principleCount(t) {
    return (t.match(/必须|不可|不得|禁止|优先|真值|铁律|永远|不可变|不可动|先.*才|公理/g) || []).length;
  }

  const blocks = keys.map(k => {
    const b = items[k];
    const t = b.text || '';
    return {
      key: k, D: density(t), pc: principleCount(t),
      hasCoords: Object.keys(b.coords || {}).length > 0,
      coordCount: Object.keys(b.coords || {}).length,
      isPrinciple: principleCount(t) >= 2,
      layer: b.layer || '',
      links: (b.links || []).filter(l => l.kind !== 'same_source'),
    };
  });

  const principles = blocks.filter(b => b.isPrinciple);
  const instances = blocks.filter(b => !b.isPrinciple);
  const totalD = blocks.reduce((s, b) => s + b.D, 0);
  const totalAxes = blocks.reduce((s, b) => s + b.coordCount, 0);

  // ═══ 标准模式输出 ═══
  const report = {
    mode: quality,
    store: path.basename(storePath),
    total: keys.length,
    principles: principles.length,
    instances: instances.length,
    totalD, totalAxes,
    dilution: totalAxes ? +(totalD / totalAxes).toFixed(1) : null,
    unlocatedPrinciples: principles.filter(b => !b.hasCoords).length,
    noSemanticLinks: blocks.filter(b => b.links.length === 0).length,
  };

  // ═══ 高质量模式：结构识别→完整性→质量印证 ═══
  if (quality === 'high') {
    // 1. 结构识别：找声明边（上下级）
    const DECL_RE = /上位[权威]*[：:]\s*[`「]?(.{3,50}?)[`」\n>]/g;
    const declaredEdges = [];
    for (const b of blocks) {
      const t = items[b.key].text || '';
      let m;
      const re = new RegExp(DECL_RE.source, DECL_RE.flags);
      while ((m = re.exec(t)) !== null) {
        declaredEdges.push({ from: b.key, hint: m[1].replace(/[`「」\s]/g, '').slice(0, 40) });
      }
    }

    // 2. 完整性验证
    const principlesLocated = principles.filter(b => b.hasCoords).length;
    const principlesWithParent = principles.filter(b => {
      const t = items[b.key].text || '';
      return /上位|源自|从.*推导|落地公理/.test(t) || b.links.length > 0;
    }).length;
    const principlesWithChildren = principles.filter(b => {
      // 有别的块声明指向它
      return declaredEdges.some(e => e.hint && b.key.toLowerCase().includes(e.hint.toLowerCase().slice(0, 8)));
    }).length;

    // 3. 质量印证：结构体量 vs 落位体量
    const expectedVolume = principles.length; // 应落位的原理数
    const actualVolume = principlesLocated;   // 实际有坐标的原理数
    const connectedVolume = principlesWithParent; // 接了上级的
    const gap = expectedVolume - actualVolume;
    const connectionRate = expectedVolume ? +(connectedVolume / expectedVolume * 100).toFixed(1) : 0;

    report.structure = {
      declaredEdges: declaredEdges.length,
      principlesLocated,
      principlesWithParent,
      principlesWithChildren,
      expectedVolume,
      actualVolume,
      gap,
      connectionRate,
      verdict: gap === 0 && connectionRate >= 80 ? 'PASS'
        : gap <= 3 && connectionRate >= 50 ? 'PARTIAL'
        : 'FAIL',
    };

    // 缺口明细
    report.structure.missing = principles.filter(b => !b.hasCoords).map(b => ({
      address: b.key, D: b.D, pc: b.pc, layer: b.layer,
      hasParent: /上位|源自|从.*推导/.test(items[b.key].text || ''),
    }));
  }

  return report;
}

// ═══ CLI ═══
if (require.main === module) {
  const file = process.argv[2];
  if (!file) { console.log('用法: node deep_organize.cjs <仓.json> [--quality high]'); process.exit(1); }
  const qIdx = process.argv.indexOf('--quality');
  const quality = qIdx > 0 ? process.argv[qIdx + 1] : 'standard';
  const r = deepOrganize(file, { quality });

  // 人话输出
  console.log(`【深度整理·${r.mode === 'high' ? '高质量' : '标准'}模式】`);
  console.log(`仓: ${r.store} | 块: ${r.total} | 原理: ${r.principles} | 实例: ${r.instances}`);
  console.log(`总密度D=${r.totalD} | 总轴=${r.totalAxes} | 稀释比=${r.dilution ?? 'N/A'}`);
  console.log(`原理无坐标: ${r.unlocatedPrinciples} | 无语义边: ${r.noSemanticLinks}`);

  if (r.structure) {
    const s = r.structure;
    console.log(`\n【结构质量印证】`);
    console.log(`声明边: ${s.declaredEdges} | 原理已落位: ${s.principlesLocated}/${s.expectedVolume}`);
    console.log(`接上级: ${s.principlesWithParent} | 有下级: ${s.principlesWithChildren}`);
    console.log(`连接率: ${s.connectionRate}% | 缺口: ${s.gap}块`);
    console.log(`判定: ${s.verdict}`);
    if (s.missing.length) {
      console.log(`\n【缺口明细】`);
      for (const m of s.missing.slice(0, 8)) {
        console.log(`  ${m.address.split('/').pop()} D=${m.D} 公理句=${m.pc} ${m.hasParent ? '有上级声明' : '无上级'}`);
      }
    }
  }
}

module.exports = { deepOrganize };
