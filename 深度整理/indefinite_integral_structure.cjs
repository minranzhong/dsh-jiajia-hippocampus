#!/usr/bin/env node
// limit_structure_v5.cjs — 极限结构识别（微积分结构版）
// 极限＝不可达静态标签（内容间吸引）
// 导数＝极限状态下的变化率（课本定义）
// 微分＝导数与极限切分（分词器/密度信号）
// 积分＝导数与极限累积（结构地图）
// 三者共同指向一个微积分结构。余项＝导数未定义＝积分空洞。
const fs = require('fs');
const file = process.argv[2];
if (!file) { console.log('用法: node limit_structure_v5.cjs <仓.json> [--out report.md]'); process.exit(1); }
const outIdx = process.argv.indexOf('--out');
const outFile = outIdx > 0 ? process.argv[outIdx + 1] : null;

const j = JSON.parse(fs.readFileSync(file, 'utf8'));
const items = j.items;
const keys = Object.keys(items);
const LIMIT_LABEL = process.argv[5] || process.argv[4] || '绘画公理全集'; // 兼容有无--out
// 兼容双格式：text字段 或 key即文本
function getText(k) { return (items[k] && items[k].text) || k; }

// ═══ 别名表（解决"基座"歧义：基座＝总纲，不是SAI）═══
const ALIAS = { '基座': '00_骨架基座_总纲', '总纲': '00_骨架基座_总纲', '主干宪章': 'trunk-charter', 'painting-vector-engine': 'painting-vector-engine' };

// ═══ 声明模式（金标准：作者写死的导数）═══
const DECL = [
  { re: /上位[权威]*[：:]\s*[`「]?(.{3,60}?)[`」\n>]/g, type: 'governed', cap: 1 },
  { re: /从(.{2,25}?)推导/g, type: 'derivative', cap: 1 },
  { re: /源自[：:]\s*(.{2,40})/g, type: 'governed', cap: 1 },
  { re: /落地公理/g, type: 'derivative', cap: 0 },
  { re: /第([一二三四五六七八九十\d]+)原则/g, type: 'derivative', cap: 1 },
  { re: /不可变[（(]骨架[)）]/g, type: 'boundary', cap: 0 },
  { re: /主权原点/g, type: 'boundary', cap: 0 },
  { re: /审美熔断/g, type: 'boundary', cap: 0 },
  { re: /物理隔离/g, type: 'boundary', cap: 0 },
  { re: /红线[：:．.]/g, type: 'boundary', cap: 0 },
  { re: /对[该基]*的旋转|机制\s*[AB]/g, type: 'derivative', cap: 0 },
];

// ═══ resolve：别名优先→全名匹配→同文件取@1→跨文件歧义 ═══
function resolve(hint) {
  if (!hint) return { target: null, candidates: [] };
  let h = hint.toLowerCase().replace(/[`「」\s]/g, '').replace(/\.md$/, '');
  // 别名展开
  for (const [alias, full] of Object.entries(ALIAS)) {
    if (h === alias || h.includes(alias)) { h = full.toLowerCase(); break; }
  }
  const candidates = [];
  for (const k of keys) {
    const name = k.split('/').pop().replace(/\.md.*$/, '').toLowerCase();
    if (name.includes(h) || h.includes(name)) candidates.push(k);
  }
  if (candidates.length === 0) return { target: null, candidates: [] };
  const files = [...new Set(candidates.map(c => c.replace(/@\d+$/, '')))];
  if (files.length === 1) {
    const rep = candidates.sort((a, b) => parseInt(a.split('@')[1] || '0') - parseInt(b.split('@')[1] || '0'))[0];
    return { target: rep, candidates };
  }
  return { target: null, candidates };
}

// ═══ 扫描全文提取声明（不切分，保留header完整）═══
const allHits = [];
for (const k of keys) {
  const t = getText(k);
  for (const p of DECL) {
    const re = new RegExp(p.re.source, p.re.flags);
    let m;
    while ((m = re.exec(t)) !== null) {
      const lineStart = t.lastIndexOf('\n', m.index) + 1;
      const lineEnd = t.indexOf('\n', m.index);
      const line = t.slice(lineStart, lineEnd > 0 ? lineEnd : t.length).trim();
      let hint = p.cap && m[p.cap] ? m[p.cap].replace(/[`「」\s]/g, '').replace(/\.md$/, '').slice(0, 40) : null;
      if (/落地公理|第.*原则/.test(m[0])) hint = 'trunk-charter';
      const { target, candidates } = resolve(hint);
      allHits.push({
        from: k, type: p.type, evidence: m[0].replace(/\s+/g, ' ').slice(0, 60),
        line: line.slice(0, 100), hint, target, candidates,
        status: target ? 'resolved' : (candidates.length > 1 ? 'ambiguous' : (hint ? 'unresolved' : 'boundary_self'))
      });
    }
  }
}

// ═══ 透明账目 ═══
const resolved = allHits.filter(h => h.status === 'resolved' && h.target !== h.from);
const boundaries = allHits.filter(h => h.type === 'boundary');
const ambiguous = allHits.filter(h => h.status === 'ambiguous');
const unresolved = allHits.filter(h => h.status === 'unresolved');
const selfRef = allHits.filter(h => h.status === 'resolved' && h.target === h.from);

// ═══ 隐式导数（变化率推理：无声明块向哪个原理收敛）═══
// 特征库从全部原理级块提取（不只从resolved目标）
const GENERIC = new Set(['参数','物理','执行','逻辑','模型','环境','状态','系统','任务','结果','动作','输入','输出','用户','指令','文件','路径','配置','节点','数据','信息','处理','方式','方法','过程','内容','结构','功能','能力','要求','条件','规则','标准','定义','描述','说明','记录','文档','知识','记忆','绘画','推理','空间','时间','必须','严禁','不得','禁止','不可','永远','强制']);
const PRINCIPLE_LAYER = /公理|审美|治理|主框架|CVS|HDRVL|知识穹顶/;
const PRINCIPLE_CONTENT = /铁律|纪律|原则|必须|不可|禁止|永远|一律|规矩/;
// 决策标识别（多决策/临时决策/场景决策的已有标签＝微积分贡献）
const DECISION_MARKERS = /决策·|importance=critical|环境·P|临时决策|场景决策|裁定|作者定|作者纠正|项目约定/;
const principleTerms = {};
for (const k of keys) {
  const b = items[k];
  const t = getText(k);
  const hasLayer = PRINCIPLE_LAYER.test(b.layer || b.level || '');
  const contentPC = (t.match(/铁律|纪律|原则|必须|不可|禁止|永远|一律/g) || []).length;
  // 浓度档位：相对浓度＝标记数/D，不是绝对计数（佳佳单位规定）
  const zh = (t.match(/[\u4e00-\u9fff]/g) || []).length;
  const en = (t.match(/[A-Za-z]+/g) || []).length;
  const D = Math.max(Math.ceil(zh / 1.7) + en, 1);
  const concentration = contentPC / D;
  // 浓度≥0.05＝原理（原子D=2有1标记=0.5✓；大块D=100有2标记=0.02✗）
  // 原子级（D<50）：≥1标记即原理；块级（D≥50）：相对浓度≥0.05
  // 决策标（多决策/临时/场景）＝已有微积分标签，直接认为结构贡献
  const hasDecisionMark = DECISION_MARKERS.test(t);
  const isPrincipleByContent = D < 50 ? contentPC >= 1 : concentration >= 0.05;
  if (!hasLayer && !isPrincipleByContent && !hasDecisionMark) continue;
  if (hasLayer && !PRINCIPLE_CONTENT.test(t) && !isPrincipleByContent && !hasDecisionMark) continue;
  const terms = (t.match(/[\u4e00-\u9fff]{3,8}/g) || []).filter(w => !GENERIC.has(w));
  const fileKey = k.replace(/@\d+$/, '');
  if (!principleTerms[fileKey]) principleTerms[fileKey] = new Set();
  for (const w of terms.slice(0, 30)) principleTerms[fileKey].add(w);
}
// 对无声明块检查特征命中（阈值≥2，扩大覆盖）
const declaredBlocks = new Set(allHits.map(h => h.from));
const implicitEdges = [];
const orphanBlocks = [];
for (const k of keys) {
  if (declaredBlocks.has(k)) continue;
  const t = getText(k);
  let bestTarget = null, bestHits = [];
  for (const [target, terms] of Object.entries(principleTerms)) {
    const hits = [...terms].filter(w => t.includes(w));
    if (hits.length > bestHits.length) { bestHits = hits; bestTarget = target; }
  }
  if (bestHits.length >= 2) {
    const rep = keys.find(k2 => k2.startsWith(bestTarget + '@')) || bestTarget + '@1';
    implicitEdges.push({ from: k, to: rep, hits: bestHits.slice(0, 4), type: 'implicit_governed' });
  } else {
    orphanBlocks.push(k);
  }
}

// ═══ 输出积分地图 ═══
const byTarget = {};
for (const e of [...resolved, ...implicitEdges]) {
  const t = e.target || e.to;
  if (!byTarget[t]) byTarget[t] = [];
  byTarget[t].push(e);
}
const sorted = Object.entries(byTarget).sort((a, b) => b[1].length - a[1].length);
const covered = new Set([...resolved.map(e => e.from), ...implicitEdges.map(e => e.from)]).size;

let R = `# 极限结构识别 v5 · 微积分结构地图\n\n`;
R += `> 极限: **${LIMIT_LABEL}**（不可达静态边界）\n`;
R += `> 导数＝极限状态下变化率 | 微分＝导数与极限切分 | 积分＝导数与极限累积\n`;
R += `> 仓: ${file.split(/[\\/]/).pop()} | 块: ${keys.length}\n\n`;
R += `## 透明账目\n| 类别 | 数量 |\n|---|---|\n`;
R += `| 声明命中总 | ${allHits.length} |\n| 已解析真边 | ${resolved.length} |\n`;
R += `| 自身边界 | ${boundaries.length} |\n| 多候选歧义 | ${ambiguous.length} |\n`;
R += `| 目标未找到 | ${unresolved.length} |\n| 自指排除 | ${selfRef.length} |\n`;
R += `| 隐式导数（特征≥2）| ${implicitEdges.length} |\n| 孤儿（导数未定义）| ${orphanBlocks.length} |\n`;
R += `| **积分覆盖** | **${covered}/${keys.length} = ${(covered/keys.length*100).toFixed(1)}%** |\n`;
R += `| **余项** | **${orphanBlocks.length}/${keys.length} = ${(orphanBlocks.length/keys.length*100).toFixed(1)}%** |\n\n`;

R += `## 引力中心（显式＋隐式）\n\n`;
for (const [target, es] of sorted.slice(0, 12)) {
  const ex = es.filter(e => e.type !== 'implicit_governed').length;
  const im = es.filter(e => e.type === 'implicit_governed').length;
  R += `### ${target.split('/').pop()} ← ${es.length}（显式${ex}＋隐式${im}）\n`;
  for (const e of es.slice(0, 4)) {
    R += `- [${e.type}] ${e.from.split('/').pop()}`;
    if (e.evidence) R += ` — "${e.evidence}"`;
    if (e.hits) R += ` — 特征:${e.hits.join(',')}`;
    R += '\n';
  }
  R += '\n';
}

R += `## 边界（ε）\n`;
for (const e of boundaries) R += `- ${e.from.split('/').pop()}: "${e.evidence}"\n`;

R += `\n## 歧义/未解析\n`;
for (const e of [...ambiguous, ...unresolved].slice(0, 8))
  R += `- ${e.from.split('/').pop()}: "${e.evidence}" → ${e.candidates.length > 3 ? e.candidates.length + '候选' : e.candidates.map(c=>c.split('/').pop()).join('|') || '无'}\n`;

R += `\n## 余项（前15）\n`;
for (const k of orphanBlocks.slice(0, 15)) R += `- ${k.split('/').pop()} [${items[k].layer || '?'}]\n`;

R += `\n## 大头\n余项${orphanBlocks.length}块＝导数未定义＝积分空洞。大头在弱吸引（命中1）区域。\n`;

// ═══ 引擎路由层（路由建议；实际执行见 hippo1/joint_engine.py）═══
// 基本引擎只做机械识别；这里只产出路由标签，不调用模型
const ENGINE_ROUTES = {
  'math-principles': /因为|所以|导致|机制|速率|阈值|因果|原理|定律|方程|转化|守恒/,
  'numerical-semantic': /\d+%|\d+:\d+|比例|频率|浓度|温度|哈希|SHA|440|Hz|mm|倍|度/,
  'programmer-common-sense': /架构|设计|接口|模块|解耦|封装|对象|指针|缓存|分布式|不可变|寻址/,
  'model-reasoning': /历史|文化|传播|交流|衰落|起源|演变|免疫|修复|编辑|贸易|宗教/,
};
const routing = [];
for (const k of keys) {
  const t = getText(k);
  const engines = [];
  for (const [eng, re] of Object.entries(ENGINE_ROUTES)) {
    if (re.test(t)) engines.push(eng);
  }
  if (engines.length === 0) engines.push('model-reasoning'); // 默认交模型推理
  routing.push({ address: k, engines, text: t.slice(0, 50) });
}
// 跨原子连接路由：有隐式连接的→需联合引擎做因果推导
const crossRoutes = implicitEdges.filter(e => e.from !== e.to).map(e => ({
  from: e.from, to: e.to, engine: 'model-reasoning', reason: '跨原子因果推导需联合引擎'
}));

R += `\n## 引擎路由（交给联合推理执行器）\n\n`;
R += `基本引擎已完成机械识别。以下为按关键词规则给出的路由建议；要实际推理，请运行 \`python -m hippo1.joint_engine --store <本结构化仓>\`（需配置 OpenAI 兼容后端）。\n\n`;
R += `| 原子 | 路由引擎 | 内容 |\n|---|---|---|\n`;
for (const r of routing.slice(0, 20)) {
  R += `| ${r.address.split('/').pop().slice(0,20)} | ${r.engines.join('+')} | ${r.text.replace(/\s+/g,' ').slice(0,35)} |\n`;
}
if (crossRoutes.length) {
  R += `\n跨原子推导路由：\n`;
  for (const c of crossRoutes) R += `- ${c.from.split('/').pop()} → ${c.to.split('/').pop()}：${c.engine}（${c.reason}）\n`;
} else {
  R += `\n跨原子推导：当前0条（基本引擎未产出跨原子连接）。\n`;
}
R += `\n**说明：本脚本只产出路由标签，不调用模型。** 基本引擎管机械识别；深度推理由 \`hippo1.joint_engine\` 执行，模型产出是候选，不是已证实事实。\n`;

if (outFile) { fs.writeFileSync(outFile, R, 'utf8'); console.log('写入:', outFile); }
else console.log(R);
console.log(`真边${resolved.length} | 边界${boundaries.length} | 隐式${implicitEdges.length} | 孤儿${orphanBlocks.length} | 覆盖${(covered/keys.length*100).toFixed(1)}%`);

// ═══ 结构回写（单向：输出新仓含结构边，源文件不动）═══
// 把积分结构边存进仓，consult/sleep 才能读到结构
const storeOut = file.replace('.json', '_structured.json');
const updatedItems = JSON.parse(JSON.stringify(items)); // deep copy
let edgesWritten = 0;
// 写入已解析真边
for (const e of resolved) {
  if (!updatedItems[e.from]) continue;
  if (!updatedItems[e.from].links) updatedItems[e.from].links = [];
  updatedItems[e.from].links.push({ to: e.to, kind: 'structural', type: e.type, evidence: e.evidence });
  edgesWritten++;
}
// 写入隐式边（排除自匹配）
for (const e of implicitEdges) {
  if (e.from === e.to || e.from === e.to + '@1') continue; // 排除自指
  if (!updatedItems[e.from]) continue;
  if (!updatedItems[e.from].links) updatedItems[e.from].links = [];
  updatedItems[e.from].links.push({ to: e.to, kind: 'structural_implicit', hits: e.hits });
  edgesWritten++;
}
// 写入引擎路由标签
for (const r of routing) {
  if (updatedItems[r.address]) updatedItems[r.address].engine_route = r.engines;
}
const structuredStore = { schema: j.schema || 'hippo1-standard-store/1.0', engine: j.engine || '', items: updatedItems, structure_added: { edges: edgesWritten, date: new Date().toISOString() }, engine_routes: routing, engine_cross_routes: crossRoutes };
fs.writeFileSync(storeOut, JSON.stringify(structuredStore, null, 2), 'utf8');
console.log(`结构回写：${edgesWritten} 条结构边 → ${storeOut.split(/[\\/]/).pop()}（源未改）`);
