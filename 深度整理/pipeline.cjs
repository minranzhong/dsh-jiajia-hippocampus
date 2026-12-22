#!/usr/bin/env node
/**
 * pipeline.cjs — 管线编排器（先积分再一切）
 * 按审过的决策报告顺序接通各脚本，单向传递产物。
 *
 * 用法：node pipeline.cjs <标准仓.json> [--skip-sleep] [--out-dir dir]
 *
 * 管线序：
 *   density_signal(体检) → indefinite_integral(积分+回写)
 *   → differential_assembly(微分组装) → deep_organize(验收)
 *   → 输出结构化仓（供 consult/sleep 使用）
 */
const { execSync } = require('child_process');
const fs = require('fs');
const path = require('path');

const store = process.argv[2];
if (!store) { console.log('用法: node pipeline.cjs <标准仓.json> [--out-dir dir]'); process.exit(1); }
const outIdx = process.argv.indexOf('--out-dir');
const outDir = outIdx > 0 ? process.argv[outIdx + 1] : path.dirname(store);
const DIR = __dirname;
const base = path.basename(store, '.json');

function run(script, args, label) {
  const cmd = `node "${path.join(DIR, script)}" ${args}`;
  console.log(`\n═══ ${label} ═══`);
  try {
    const out = execSync(cmd, { encoding: 'utf8', timeout: 60000, cwd: DIR });
    const lines = out.trim().split('\n');
    // 只打最后几行摘要
    console.log(lines.slice(-4).join('\n'));
    return out;
  } catch (e) {
    console.log('ERROR:', e.message.slice(0, 200));
    return null;
  }
}

console.log(`【管线启动】${base}`);
console.log(`原则：先积分再一切。单向传递，源不改。`);

// ═══ Step 1: 密度体检（积分前唯一合法操作）═══
run('density_signal.cjs', `"${store}" --ratio 3 --top 3`, 'Step1 密度体检（该积分了吗）');

// ═══ Step 2: 积分结构（核心：积出结构＋回写仓）═══
const structuredFile = path.join(outDir, base + '_structured.json');
run('indefinite_integral_structure.cjs', `"${store}" "原理全集"`, 'Step2 积分结构（∫积出＋回写）');

// 确认回写产物存在
if (!fs.existsSync(structuredFile)) {
  console.log('\n⚠️ 积分回写文件未生成，管线中断。');
  process.exit(1);
}
console.log(`\n积分产物：${path.basename(structuredFile)}`);

// ═══ Step 3: 微分组装（积分后切局部项）═══
const diffFile = path.join(outDir, base + '_differential.json');
run('differential_assembly.cjs', `"${structuredFile}" --out "${diffFile}"`, 'Step3 微分组装（d/dx切局部）');

// ═══ Step 4: 深度整理验收（积分后质量印证）═══
run('deep_organize.cjs', `"${structuredFile}" --quality high`, 'Step4 深度整理验收');

// ═══ Step 5: 二阶导稳定性（积分后验推演链）═══
run('second_derivative.cjs', `"${structuredFile}"`, 'Step5 二阶导稳定性');

// ═══ 管线完成 ═══
console.log(`\n═══ 管线完成 ═══`);
console.log(`产物：`);
console.log(`  结构化仓：${path.basename(structuredFile)}（consult/sleep可读）`);
if (fs.existsSync(diffFile)) console.log(`  微分项：${path.basename(diffFile)}`);
console.log(`\n下游可用：consult召回 / sleep消化 / partial_recall偏导`);
console.log(`源文件未修改。单向。`);
