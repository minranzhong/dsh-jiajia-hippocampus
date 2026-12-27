import { spawn } from 'node:child_process'
import { existsSync, mkdirSync, readdirSync, writeFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { tmpdir } from 'node:os'
import { delimiter, dirname, join, resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

/**
 * dsh-jiajia-hippocampus —— 佳佳的海马体 · DeepSeek Harness 开源插件包
 * ------------------------------------------------------------------
 * 这是独立的 DSH Host bundle：package.json 声明 dsh.bundle + cordis.patch.yml，
 * 把随包的 Python 内核（hippo1/，27 个子命令：记忆整理/回忆/文学词级尺…）
 * 注册为会话工具 `dsh-jiajia-hippocampus`。接口只做传输，不做第二真源：参数原样透传，报错原样回显。
 *
 * 开源可移植：
 *   · 引擎根默认就是本 npm 包根目录（随包自带 hippo1/、场景资产/、06_通用尺/）；
 *   · Python 自动探测（python / python3 / py -3 / 常见安装目录），也可在插件配置里
 *     显式填 python 路径；无需任何本机硬编码路径；
 *   · 长输出落盘默认写到系统临时目录下的 hippocampus-output/（可用 outDir 覆盖）。
 */

const name = 'dsh-jiajia-hippocampus'
const inject = ['tools', 'systemPrompt']

const PACKAGE_ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const DEFAULT_OUT = join(tmpdir(), 'hippocampus-output')

async function loadHostModule(spec) {
  try {
    return await import(spec)
  } catch {}
  const bases = []
  const home = process.env.DSH_HOME
  if (home && existsSync(join(home, 'profiles'))) {
    for (const profile of readdirSync(join(home, 'profiles'))) {
      bases.push(join(home, 'profiles', profile))
    }
  }
  let dir = process.resourcesPath || dirname(fileURLToPath(import.meta.url))
  for (let up = 0; up < 8 && dir !== dirname(dir); up++, dir = dirname(dir)) {
    bases.push(dir)
  }
  for (const base of bases) {
    try {
      const resolved = createRequire(join(base, 'noop.js')).resolve(spec)
      return await import(pathToFileURL(resolved).href)
    } catch {}
  }
  return null
}

const schemaModule = await loadHostModule('@deepseek-ai/schemastery')
const z = schemaModule ? (schemaModule.default ?? schemaModule) : null
const dshToolsModule = await loadHostModule('@deepseek-ai/dsh-tools')
// defineTool 只做校验、原样返回定义；恒等兜底与在位 defineTool 契约一致
const defineTool = dshToolsModule?.defineTool ?? ((tool) => tool)

// 真 Config：schemastery 可用时给类型与默认值；不可用时宽松直通（不缺省炸）
const Config = z
  ? z.object({
      root: z.string().default(PACKAGE_ROOT),
      python: z.string().default(''),
      outDir: z.string().default(''),
    })
  : { '~standard': { validate: (value) => ({ value: value ?? {} }), types: {} } }

const COMMANDS = [
  'accept', 'read', 'rooms', 'lookup', 'house', 'register', 'registry',
  'route', 'activity', 'freeze', 'langcheck', 'organize', 'sentinel',
  'concepts', 'changelog', 'merge', 'suspects', 'sweep', 'audit', 'view',
  'nerve', 'cards', 'sleep', 'consult', 'export', 'regrade', 'litwords',
]

// 慢命令的默认超时（省得每次手填 timeout_ms；仍可用参数覆盖）
const SLOW = new Set(['organize', 'sleep', 'export', 'audit', 'merge', 'sentinel', 'view', 'suspects'])
const FAST_MS = 60000
const SLOW_MS = 300000

// 非零退出码语义（CLI 设计性发声，不是崩溃）——命中时附一行说明防误读
const EXIT_NOTES = {
  audit: { 1: 'exit=1 是违宪条目逐条点名（仓宪体检设计发声），非崩溃' },
  accept: { 2: 'exit=2 是七问闸拒绝该尺（报而不裁），非崩溃' },
  register: { 2: 'exit=2 是注册五问/口令闸拒绝，非崩溃' },
  langcheck: { 3: 'exit=3 是检出语言层不变式违例（报而不裁），非崩溃' },
  sweep: { 5: 'exit=5 是巡检发现红灯，逐条见上，非崩溃' },
  cards: { 1: 'exit=1 常见为磁铁未装/牌层无锚向量，如实报，非崩溃' },
}

const MAX_INLINE = 6000

function pythonCandidates(config) {
  const out = []
  const seen = new Set()
  const add = (cmd, prefix = []) => {
    const clean = String(cmd ?? '').trim()
    if (!clean) return
    const key = `${clean}|${prefix.join(' ')}`
    if (seen.has(key)) return
    seen.add(key)
    out.push({ cmd: clean, prefix })
  }
  if (config?.python) add(config.python)
  for (const key of ['HIPPO_PYTHON', 'DSH_HIPPO_PYTHON']) {
    if (process.env[key]) add(process.env[key])
  }
  if (process.platform === 'win32') {
    add('python')
    add('python3')
    add('py', ['-3'])
    const base = join(process.env.LOCALAPPDATA || '', 'Programs', 'Python')
    try {
      for (const d of readdirSync(base)) {
        if (/^Python3/i.test(d)) add(join(base, d, 'python.exe'))
      }
    } catch {}
  } else {
    add('python3')
    add('python')
  }
  return out
}

function runOnce(candidate, root, command, argv, timeoutMs) {
  return new Promise((resolvePromise, reject) => {
    let child
    try {
      child = spawn(candidate.cmd, [...candidate.prefix, '-m', 'hippo1.cli', command, ...argv], {
        cwd: root,
        windowsHide: true,
        env: {
          ...process.env,
          PYTHONPATH: [root, process.env.PYTHONPATH].filter(Boolean).join(delimiter),
          PYTHONIOENCODING: 'utf-8',
          PYTHONUTF8: '1',
          HIPPO_HOME: root,
        },
        stdio: ['ignore', 'pipe', 'pipe'],
      })
    } catch (e) {
      reject(e)
      return
    }
    let out = ''
    let err = ''
    const timer = setTimeout(() => {
      try { child.kill() } catch {}
      const e = new Error(`dsh-jiajia-hippocampus ${command} 超时 ${timeoutMs}ms（大仓可用 timeout_ms 调大）`)
      e.code = 'ETIMEDOUT'
      reject(e)
    }, timeoutMs)
    child.stdout.on('data', (d) => { out += d.toString() })
    child.stderr.on('data', (d) => { err += d.toString() })
    child.on('error', (e) => { clearTimeout(timer); reject(e) })
    child.on('close', (code) => {
      clearTimeout(timer)
      resolvePromise({ code, out, err })
    })
  })
}

async function runCli(config, command, argv, timeoutMs) {
  const root = config?.root || PACKAGE_ROOT
  if (!existsSync(join(root, 'hippo1', 'cli.py'))) {
    throw new Error(`找不到海马体内核：${join(root, 'hippo1', 'cli.py')}。请检查插件配置 root（默认应为插件包根目录）。`)
  }
  const candidates = pythonCandidates(config)
  let lastErr = null
  for (const candidate of candidates) {
    try {
      return await runOnce(candidate, root, command, argv, timeoutMs)
    } catch (e) {
      if (e && (e.code === 'ENOENT' || e.code === 'EACCES')) {
        lastErr = e
        continue
      }
      throw e
    }
  }
  const tried = candidates.map((c) => [c.cmd, ...c.prefix].join(' ')).join(' / ') || '(无)'
  throw new Error(
    `找不到可用的 Python 3（试过：${tried}）。海马体需要 Python 3（建议 3.10+）；` +
    `请把 python 加进 PATH，或在插件配置里设置 python 为 python.exe 的完整路径。` +
    `${lastErr?.message ? ` 最后错误：${lastErr.message}` : ''}`,
  )
}

function inline(outDir, command, body) {
  if (body.length <= MAX_INLINE) return body
  let where = ''
  try {
    mkdirSync(outDir, { recursive: true })
    const stamp = new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19)
    where = join(outDir, `${stamp}_${command}.log`)
    writeFileSync(where, body, 'utf-8')
  } catch {}
  return `${body.slice(0, MAX_INLINE)}\n…（输出 ${body.length} 字符已截断${
    where ? `；全文落盘：${where}` : '；可加 --json 或缩小范围'}）`
}

function apply(ctx, config = {}) {
  const outDir = config?.outDir || DEFAULT_OUT

  const tool = defineTool({
    name: 'dsh-jiajia-hippocampus',
    description:
      '海马体是佳佳的本地长期记忆整理与检索助手：把聊天记录/会话档案整理成可检索、带原文出处的记忆库，' +
      '需要时回忆以前说过的内容，也能合并重复记忆、体检记忆库、导出给别的 AI 使用。' +
      '常用：consult（回忆/查询，需 --store 整库.json）｜organize（整理会话档案，需 --file --registry --out）｜' +
      'merge（合并多个库）｜audit / view（体检与问题名单）｜sleep（按轮巩固）｜export（导出给其他 AI）｜registry（查看尺表）。' +
      '文学写作/编辑需要逐词看文学质感时用 litwords（--word 读词／--text 读一段／--self-check 自检，随包 952 词×9 把词级文学尺，开箱即用）。' +
      'command 选子命令，argv 原样传 CLI 参数；参数不确定就先传 ["--help"] 读原文。' +
      '原则：找到才答、带原文出处，找不到或不确定就如实交人；非零退出码多为体检发现，会在结果开头解释，不是崩溃。',
    parameters: {
      command: {
        type: 'string', required: true,
        description: `${COMMANDS.length} 子命令之一：${COMMANDS.join(' ')}。不在表内直接拒绝并列可用值。`,
      },
      argv: {
        type: 'array', required: false,
        items: { type: 'string' },
        description: 'CLI 参数 token 列表，原样透传；flag 与其值分两项，如 ["--store","D:/x/整仓.json"]。',
      },
      timeout_ms: {
        type: 'number', required: false,
        description: '超时毫秒。默认：快命令 60000，organize/sleep/export/audit/merge 等 300000。',
      },
    },
    output: {
      schema: {
        type: 'object',
        additionalProperties: false,
        properties: { text: { type: 'string' } },
        required: ['text'],
      },
      render(_args, value) {
        return [{ type: 'text', text: value.text }]
      },
    },
    async execute(args) {
      const command = String(args?.command ?? '').trim()
      if (!COMMANDS.includes(command)) {
        return { text: `命令不在场：${command || '(空)'}\n可用：${COMMANDS.join(' ')}` }
      }
      const argv = (Array.isArray(args?.argv) ? args.argv : [])
        .map((t) => String(t))
        .filter((t) => t && !t.includes('\0'))
      const timeoutMs = Number(args?.timeout_ms) || (SLOW.has(command) ? SLOW_MS : FAST_MS)
      try {
        const r = await runCli(config, command, argv, timeoutMs)
        const body = [String(r.out ?? '').trim(), String(r.err ?? '').trim()]
          .filter(Boolean).join('\n---stderr---\n')
        const note = EXIT_NOTES[command]?.[r.code]
        const head = `exit=${r.code}${note ? `（${note}）` : ''}`
        return { text: `${head}\n${inline(outDir, command, body || '(无输出)')}` }
      } catch (e) {
        return { text: `dsh-jiajia-hippocampus 调用失败：${e?.message || e}` }
      }
    },
  })

  ctx.tools.register(tool)
  ctx.systemPrompt?.section?.({
    name: 'tool:dsh-jiajia-hippocampus',
    order: 210,
    text: '海马体记忆助手（dsh-jiajia-hippocampus）已接入：当用户要你整理会话档案、回忆以前说过的内容、合并或检查记忆库时，调用 dsh-jiajia-hippocampus 工具。' +
      '先查再答，引用原文出处；查不到或拿不准就如实告诉用户，不要编造。' +
      '用法速查：包根《快速入门.md》（我要干什么→敲哪句）。' +
      '红线：临时尺可自造；长期尺注册必须主人明文授权口令（【尺子登记授权】/【海马体注册确认】/【自定义度量确认】之一）才允许 regrade --to longterm；通用尺 18 轴禁止主动提议修改，动锚句＝重冻旧房间号作废；活动层产物只是候选永不写回坐标层。详见 说明书/尺子体系权责说明.md。' +
      '常用子命令：consult（查询，--store）、organize（整理会话，--file/--registry/--out）、merge、audit、view、sleep、export；参数不确定先传 argv:["--help"]。' +
      '用户要给小说/文章做逐词文学质感分析时用 litwords：--word 读词、--text 读一段、--self-check 自检（随包 952 词库＋9 把词级文学尺，不硬猜未知词）。' +
      '要用深度整理（从混合内容挖原理）/视觉记忆/joint_engine 联合推理时：先读包根《1.0版本说明书.md》，再按增量册《1.2.1版本说明书.md》的脚本动线操作（如 node 深度整理/pipeline.cjs <标准仓.json>）。' +
      '神经活动层：整理规则可由用户自定义编辑——读完说明书后可改 脚本层/神经逻辑层/nerve_wiring.py 的反射弧与 distill_loop 代谢环让 Agent 跑自主循环（神经信号用 cli nerve 查通路，经验牌用 cli cards，默认 dry-run；审计只写台账不回写仓）。' +
      '存放位置规约（防扁平堆积）：日常情景记忆才入主仓 _生/_整；深度整理产物、joint_engine 报告、视觉测量结果、导出件一律分仓独立存放，禁止平铺混进记忆主仓；跨场景带前缀（LIT-/PNT-等），落库前先定归属，拿不准先问主人。详见《快速入门.md》二点五节决策表。' +
      '非零退出码多为体检发现并会附解释，不是崩溃。',
  })
}

export { Config, apply, inject, name }
