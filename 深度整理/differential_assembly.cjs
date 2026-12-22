#!/usr/bin/env node
/**
 * differential_assembly.cjs — 微分组装
 *
 * 微分≠导数。导数＝切出来的变化率（结果）。微分＝怎么切的动作＋切出来指向哪个局部集体。
 * 本脚本：把积分结果（整体结构）还原切分成可寻址、可偏导、可溯源的微分项。
 *
 * 用法：
 *   node differential_assembly.cjs <仓.json> [--out differential.json]
 *
 * 每个微分项携带：
 *   - 原坐标（源地址）
 *   - 局部集体（上级＋下级＋所在轴＝导数所在集体）
 *   - 变化率（导数结果）
 *   - 无穷权级 1-7
 *   - 余项/间断标记
 *   - 切分动作描述（怎么切的）
 *
 * 调用：const { assemble } = require('./differential_assembly.cjs');
 */
const fs = require('fs');

function assemble(storePath) {
  const j = JSON.parse(fs.readFileSync(storePath, 'utf8'));
  const items = j.items;
  const keys = Object.keys(items);

  function density(t) {
    const zh = (t.match(/[\u4e00-\u9fff]/g) || []).length;
    const en = (t.match(/[A-Za-z]+/g) || []).length;
    return Math.ceil(zh / 1.7) + en;
  }
  function pc(t) { return (t.match(/必须|不可|不得|禁止|优先|真值|铁律|永远|不可变|不可动|公理/g) || []).length; }

  // ═══ 微分动作：按极限附近局部切分 ═══
  // 切分规则：每条公理句＝一个微分项（线性主部），剩余＝余项
  const differentials = [];

  for (const k of keys) {
    const b = items[k];
    const t = b.text || '';
    const D = density(t);
    const pcount = pc(t);
    const coords = b.coords || {};
    const hasCoords = Object.keys(coords).length > 0;
    const isPrinciple = pcount >= 2;

    // 切分动作：提取公理句（线性主部）vs 剩余（余项）
    const sentences = t.split(/[。\n]/).filter(s => s.trim().length > 8);
    const axiomSentences = sentences.filter(s => /必须|不可|不得|禁止|优先|真值|铁律|永远|不可变|不可动|公理/.test(s));
    const remainderSentences = sentences.filter(s => !/必须|不可|不得|禁止|优先|真值|铁律|永远|不可变|不可动|公理/.test(s));

    // 局部集体：上级（声明）＋下级（被引用）＋所在轴
    const parentDecl = t.match(/上位[权威]*[：:]\s*[`「]?(.{3,50}?)[`」\n>]/);
    const parent = parentDecl ? parentDecl[1].replace(/[`「」\s]/g, '').slice(0, 40) : null;
    const axes = Object.keys(coords);

    // 无穷权级判定
    let weight;
    if (!hasCoords && !isPrinciple) weight = 7; // 不定/振荡
    else if (!hasCoords && isPrinciple) weight = 6; // 过程量（待落位）
    else if (isPrinciple && pcount >= 3) weight = 4; // 主导/慢变量
    else if (isPrinciple) weight = 2; // 同阶
    else if (D < 20) weight = 1; // 高阶余项（极低权）
    else weight = 3; // 等价（可替换）

    // 间断判定：无坐标的原理＝间断（不能承重）
    const discontinuity = isPrinciple && !hasCoords;

    // 组装微分项
    differentials.push({
      address: k,
      // 切分动作
      cut: {
        method: isPrinciple ? '按公理句切（每句一个线性主部）' : '按密度切（低浓度整体为一个微分项）',
        linearPart: axiomSentences.map(s => s.replace(/[*#>\-|]/g, '').replace(/\s+/g, ' ').trim().slice(0, 80)),
        remainder: remainderSentences.length > 0 ? remainderSentences.slice(0, 2).map(s => s.replace(/\s+/g, ' ').trim().slice(0, 60)) : [],
        remainderCount: remainderSentences.length,
      },
      // 局部集体（导数所在集体）
      collective: {
        parent,
        axes,
        layer: b.layer || '',
        isPrinciple,
      },
      // 导数结果（变化率）
      derivative: {
        D,
        principleCount: pcount,
        rate: isPrinciple ? 0 : +(D / Math.max(Object.keys(coords).length, 1)).toFixed(1), // 原理＝锁定(0)，实例＝D/轴
        direction: isPrinciple ? '锁定（吸引子）' : '被吸引（实例）',
      },
      // 权级与边界
      weight,
      discontinuity,
      // 迁移坐标
      migration: {
        source: k,
        computed: parent ? '挂到' + parent : (hasCoords ? '已有坐标' : '待接上级'),
        destination: hasCoords ? '可寻址' : '待落位',
      },
    });
  }

  return differentials;
}

// ═══ CLI ═══
if (require.main === module) {
  const file = process.argv[2];
  if (!file) { console.log('用法: node differential_assembly.cjs <仓.json> [--out differential.json]'); process.exit(1); }
  const outIdx = process.argv.indexOf('--out');
  const outFile = outIdx > 0 ? process.argv[outIdx + 1] : null;

  const diffs = assemble(file);
  const principles = diffs.filter(d => d.collective.isPrinciple);
  const discontinuities = diffs.filter(d => d.discontinuity);
  const addressable = diffs.filter(d => d.migration.destination === '可寻址');

  console.log(`【微分组装完成】`);
  console.log(`微分项总数: ${diffs.length}`);
  console.log(`原理（吸引子）: ${principles.length} | 实例: ${diffs.length - principles.length}`);
  console.log(`可寻址: ${addressable.length} | 间断（不能承重）: ${discontinuities.length}`);
  console.log(`权级分布: ${[1,2,3,4,5,6,7].map(w => w + '级:' + diffs.filter(d => d.weight === w).length).join(' | ')}`);
  console.log(`\n【示例微分项（前3个原理）】`);
  for (const d of principles.slice(0, 3)) {
    console.log(`\n${d.address.split('/').pop()}`);
    console.log(`  切法: ${d.cut.method}`);
    console.log(`  线性主部: ${d.cut.linearPart[0] || '(无)'}`);
    console.log(`  余项: ${d.cut.remainderCount}条`);
    console.log(`  集体: 上级=${d.collective.parent || '无'} 轴=${d.collective.axes.join(',') || '空'}`);
    console.log(`  导数: 率=${d.derivative.rate} 方向=${d.derivative.direction}`);
    console.log(`  权级: ${d.weight} | 间断: ${d.discontinuity ? '是' : '否'}`);
  }

  if (outFile) { fs.writeFileSync(outFile, JSON.stringify(diffs, null, 2), 'utf8'); console.log('\n写入:', outFile); }
}

module.exports = { assemble };
