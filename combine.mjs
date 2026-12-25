// 抖音采集器 · 入口分发（A6）
// =============================================================================
// `douyin` 一个采集器、两种采集方式（架构 §4.2）：
//   - ws      ：CDP 截 WebSocket 帧（默认，collector.mjs）—— 礼物/弹幕/进场/关注/点赞齐全
//   - danmaku ：CDP 轮询聊天区 DOM（备选，danmaku.mjs）—— 协议改版 / 登录受限时的退路
//
// **不另立采集器**：manifest 只有一个 `douyin`，`mode` 决定跑哪个实现。
// 两个实现各自独立（不共用代码），只共用同一个入口分发。
//
// `--mode` 的优先级（这里说死，别猜）：
//   1. 命令行 `--mode=xx`（`components.py` 的 render_cmd 会把 manifest 的
//      `config.mode` 渲染成 `--mode={config.mode}` → 控制面启的就是这条）
//   2. 命令行没带 `--mode` → 读同目录 `manifest.json` 的 `config.mode`（当前默认 `ws`）
//   3. manifest 也没有 / 认不出的值 → `ws`
// 即：**命令行 `--mode` > manifest.config.mode > `ws` 兜底**。
// 两种 mode 共用 `events.mjs` / `poster.mjs`（同源 import，不是各自一份拷贝）。
// =============================================================================

import { spawn } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));

function arg(name, fallback = '') {
  const kv = process.argv.find(a => a.startsWith(`--${name}=`));
  if (kv) return kv.slice(name.length + 3);
  const i = process.argv.indexOf('--' + name);
  return i > 0 && process.argv[i + 1] ? process.argv[i + 1] : fallback;
}

function manifestMode() {
  try {
    const m = JSON.parse(readFileSync(join(HERE, 'manifest.json'), 'utf8'));
    const f = (m.config || []).find((x) => x && x.key === 'mode');
    return String((f && f.default) || '').toLowerCase();
  } catch { return ''; }
}

const mode = String(arg('mode', '') || manifestMode() || 'ws').toLowerCase();
const impl = mode === 'danmaku' ? 'danmaku.mjs' : 'collector.mjs';
// 把 `--mode=xx` 剥掉再交给实现（实现不认识它）
const argv = process.argv.slice(2).filter(a => !a.startsWith('--mode'));
const implPath = join(HERE, impl);
console.error(`[combine] mode=${mode} impl=${implPath}`);
const child = spawn(process.execPath, [implPath, ...argv], { stdio: 'inherit' });
child.on('exit', (code, sig) => process.exit(code ?? (sig ? 1 : 0)));
for (const s of ['SIGINT', 'SIGTERM']) process.on(s, () => { try { child.kill(s); } catch {} });
