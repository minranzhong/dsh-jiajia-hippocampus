// timeflow_integral.cjs — 时间流积分尺（v1.3 正解原型）
// 原理（哥哥定）：逻辑理解＝积分结构化。对时间流逐点算与上一点的相似度变化，
//   明显变化＝有新东西；再看变化对应结构内部位置（轴档位）的推理——
//   信息从"时间状态的变化"里被整理出来，不靠语义标注、不做人工归因配对。
// 用法：node timeflow_integral.cjs <atoms.jsonl> [--out r.md] [--jump 0.25]
const fs = require('fs');

const file = process.argv[2];
if (!file) { console.log('用法: node timeflow_integral.cjs <atoms.jsonl> [--out r.md] [--jump 0.25]'); process.exit(1); }
const outIdx = process.argv.indexOf('--out');
const outFile = outIdx > 0 ? process.argv[outIdx + 1] : null;
const jIdx = process.argv.indexOf('--jump');
const JUMP = jIdx > 0 ? parseFloat(process.argv[jIdx + 1]) : 0.25; // 显著变化阈值

// ── 读原子（jsonl：user/message 行按序）──
const lines = fs.readFileSync(file, 'utf8').split('\n').filter(Boolean);
const atoms = [];
for (const l of lines) {
  try {
    const j = JSON.parse(l);
    if (j.type !== 'user/message') continue;
    let text = j.data.content.map(c => c.text || '').join('').trim();
    // 剥标签前缀：[事实·初判]/[修正一]等——时间流积分必须纯靠相似度，不靠人工标注
    text = text.replace(/^\[[^\]]+\]\s*/, '');
    atoms.push(text);
  } catch (e) {}
}
if (atoms.length < 2) { console.log('原子不足2条，无法做时间流'); process.exit(0); }

// ── ngram 向量（字符 unigram+bigram，短文本更稳）──
function vec(text) {
  const v = {};
  const t = text.replace(/\s+/g, '');
  for (let i = 0; i < t.length; i++) {
    v['1:' + t[i]] = (v['1:' + t[i]] || 0) + 1;
    if (i < t.length - 1) v['2:' + t.slice(i, i + 2)] = (v['2:' + t.slice(i, i + 2)] || 0) + 1;
  }
  return v;
}
// ── 自适应阈值：sim 序列的 mean−kσ 作跳变线（相对变化检测，绝对 sim 无意义）──
function autoThreshold(sims, k) {
  const m = sims.reduce((a, b) => a + b, 0) / sims.length;
  const sd = Math.sqrt(sims.reduce((a, b) => a + (b - m) ** 2, 0) / sims.length);
  return { cut: m - k * sd, mean: m, sd };
}
function cosine(a, b) {
  let dot = 0, na = 0, nb = 0;
  for (const k in a) { na += a[k] * a[k]; if (b[k]) dot += a[k] * b[k]; }
  for (const k in b) nb += b[k] * b[k];
  return (na && nb) ? dot / Math.sqrt(na * nb) : 0;
}
// ── 结构位置读数（轴档位向量，用于"变化落在哪个内部位置"）──
const AXES = ['T', 'G', 'L'];
function posSig(vecs) { // 用词面特征粗读位置指纹：主导字集
  const top = Object.entries(vecs).sort((a, b) => b[1] - a[1]).slice(0, 8).map(x => x[0]);
  return top.join('|');
}

const V = atoms.map(vec);
const sims = [];
for (let i = 1; i < atoms.length; i++) sims.push(cosine(V[i - 1], V[i]));

const at = autoThreshold(sims, isNaN(JUMP) ? 1.0 : JUMP);
const CUT = Math.max(at.cut, 0); // sim 低于 cut ＝相对低谷＝新事件起点
const jIdx2 = null;

// ── 积分段切分：sim 相对低谷（< cut）＝新事件开始 ──
const segs = [];
let cur = [0];
for (let i = 1; i < atoms.length; i++) {
  if (sims[i - 1] < CUT) { segs.push(cur); cur = [i]; }
  else cur.push(i);
}
segs.push(cur);

// ── 每段汇总 → 段间再积分（二级：段级 sim 看"事件簇"结构）──
const segInfo = segs.map((sg, si) => {
  const merged = sg.map(i => atoms[i]).join(' ');
  return { si, idxs: sg, n: sg.length, text: merged, vec: vec(merged), first: atoms[sg[0]].slice(0, 60) };
});
const segSims = [];
for (let i = 1; i < segInfo.length; i++) segSims.push(cosine(segInfo[i - 1].vec, segInfo[i].vec));
const segAt = segSims.length ? autoThreshold(segSims, 1.0) : { cut: 0 };

let R = `# 时间流积分报告 · ${file.split(/[\\/]/).pop()}\n\n`;
R += `> 原子 ${atoms.length} 条（标签前缀已剥离，纯相似度驱动）｜逐点 sim 均值 ${at.mean.toFixed(3)} σ ${at.sd.toFixed(3)}｜自适应切点 ${CUT.toFixed(3)}（mean−${isNaN(JUMP)?1:JUMP}σ）\n\n`;
// ── 三段式记忆帧·头画面：开头完整图片记忆 ──
R += `## 头部画面（事件起点＝发生什么事情的开头，完整保留）\n\n`;
R += `> t0 ｜ 坐标可定位（内容本身有绝对位置；变化检测才交给 cos）\n\n`;
R += `> ${atoms[0]}\n\n`;
R += `## 一阶：逐点相似度曲线（相对低谷＝新事件起点）\n\n| t | sim(t-1,t) | 判定 |\n|---|---|---|\n`;
for (let i = 1; i < atoms.length; i++) {
  const jump = sims[i - 1] < CUT;
  R += `| ${i} | ${sims[i - 1].toFixed(3)} | ${jump ? '**← 相对低谷·新事件**' : '延续'} |\n`;
}
R += `\n## 二阶：积分段（时间流被积出的事件单元）\n\n`;
for (const s of segInfo) {
  R += `### 段 ${s.si + 1}（t${s.idxs.join(',') ?? s.idxs[0]}，${s.n} 原子）\n`;
  R += `- 首句：${s.first}\n`;
  if (s.si > 0) { // 动态捕捉形态：只报"相对上一段变了什么"，不报绝对坐标
    const pv = segInfo[s.si - 1].vec, added = [];
    for (const k in s.vec) if (!pv[k] && /^2:[一-龥]{2}$/.test(k)) added.push([k.slice(2), s.vec[k]]);
    added.sort((a, b) => b[1] - a[1]);
    R += `- 变化载体（相对上段新增）：${added.slice(0, 6).map(x => x[0]).join('·') || '（无显著新增＝同状态延续）'}\n`;
  }
  R += `\n`;
}
R += `## 三阶：段间动态检测（只对变化分配注意力）\n\n`;
for (let i = 1; i < segInfo.length; i++) {
  const link = segSims[i - 1];
  R += `- 段${i}→段${i + 1}：段级 sim=${link.toFixed(3)} ${link >= segAt.cut ? '＝同主题延续（并簇）' : '**＝主题切换（独立事件）**'}\n`;
}
// 聚类成事件
const events = [];
let e = [segInfo[0]];
for (let i = 1; i < segInfo.length; i++) {
  if (segSims[i - 1] >= segAt.cut) e.push(segInfo[i]);
  else { events.push(e); e = [segInfo[i]]; }
}
events.push(e);
R += `\n## 输出：时间流整理出的事件（这就是"信息"）\n\n`;
for (const ev of events) {
  // 事件名＝全簇合并后的高频中文 bigram（机械近似，不靠模型语义）
  const merged = {};
  for (const s of ev) for (const k in s.vec) if (/^2:[一-龥]{2}$/.test(k)) merged[k] = (merged[k] || 0) + s.vec[k];
  const top = Object.keys(merged).sort((a, b) => merged[b] - merged[a]).slice(0, 5).map(k => k.slice(2)).join('·');
  R += `- **事件（t${ev.flatMap(s => s.idxs).join(',')}，${ev.reduce((a, s) => a + s.n, 0)} 原子）**：${top}\n`;
}
R += `\n## 微积分读法\n\n- 逐点 sim＝导数（变化率），相对低谷＝间断点＝新事件起点（自适应 mean−kσ，不用绝对坐标）\n- 积分段＝把连续状态积成事件；段间二级积分＝事件归簇\n- 机制类比实时视觉：不逐帧全量分析，只对变化部分分配注意力——变化点、前后对照、差分内容即全部输出\n- 全程零语义标注参与——信息纯从时间状态变化中提取\n`;

// ── 三段式记忆帧·尾画面：结束时完整记忆 ──
R += `\n## 尾部画面（事件终点＝收束时的完整状态，当前有效认知）\n\n> t${atoms.length - 1} ｜ ${atoms[atoms.length - 1]}\n`;

if (outFile) { fs.writeFileSync(outFile, R, 'utf8'); console.log('写入:', outFile); }
else console.log(R);
console.log(`原子${atoms.length} | 跳变${segs.length - 1}处 | 积分段${segInfo.length} | 事件簇${events.length}`);
