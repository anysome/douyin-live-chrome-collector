#!/usr/bin/env node
/**
 * 抖音直播间弹幕读取器（CDP 方案）
 * =====================================
 *
 * **它是 `douyin` 采集器的备选 `mode`（架构 §4.2）**：`manifest.json` 的
 * `mode=danmaku` 走这里，`mode=ws`（默认）走 `collector.mjs`。
 * 不另立采集器 —— 同一个 `douyin`，同一个写入口（`POST /funlive/home/events`）。
 *
 * 原理：自己拉起一个 Chrome，用 DevTools Protocol 打开直播间页面，
 * 轮询聊天区 DOM 取出新消息，翻译成**规范事件**（A6）批量 POST 到家。
 *
 * 为什么不用无头模式：抖音对无头 UA 有拦截，聊天区 DOM 是空的。
 * 必须用真实渲染的 Chrome，窗口移到屏幕外即可（WebContentsOcclusion 关闭时也照常渲染）。
 *
 * 为什么不用逆向协议：签名一改就全线失效，且属于「规避平台管控」，被认定是加重处罚。
 * 这里只是读页面，不发弹幕、不点赞、不送礼。
 *
 * 用法（一般不用手动跑：控制台里把 douyin 的 mode 设成 danmaku 即可）：
 *   node combine.mjs --mode=danmaku --roomId=460957224524 --home=http://127.0.0.1:7390 --profile=<dir>/browser
 *
 * 首次运行会弹出 Chrome 窗口让你登录（昵称未登录时会被掩码成「钱*****」）。
 * 登录后 cookie 存在 --profile 指定的目录里，后续不用重复登录。
 */

import { spawn } from 'node:child_process';
import { existsSync, mkdirSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { homedir } from 'node:os';
import { fileURLToPath } from 'node:url';
import { normalize, systemEvent, isRiskSignal, DedupeWindow } from './events.mjs';
import { Poster } from './poster.mjs';

// ---------- 位置基准 ----------
const HERE = dirname(fileURLToPath(import.meta.url));

// 没有本地配置文件：所有参数都由控制面按 manifest 的 cmd 模板显式传进来
// （`--roomId=` / `--home=` / `--profile=` / `--cdp-port=` / `--poll=`）。这里只留进程级默认值。
//
// browserProfile 是**基于本文件位置**算出来的绝对路径，不能用相对路径：
// `resolve('browser')` 认的是 process.cwd()，换个目录启动就落到别处去了。
// 家启动时会注入 `--profile={dataDir}/browser`（DATA_ROOT/douyin-live-chrome-collector/browser），
// 这里只兜底手动启动：登录态落组件包自己的 `browser/`。
const CFG = {
  cdpPort: 9226, pollMs: 900,
  browserProfile: resolve(HERE, 'browser'),
  chromeBin: '',
};

function findChrome() {
  if (CFG.chromeBin && existsSync(CFG.chromeBin)) return CFG.chromeBin;
  const cands = process.platform === 'darwin'
    ? ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
       '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
       '/Applications/Chromium.app/Contents/MacOS/Chromium']
    : ['/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/microsoft-edge'];
  return cands.find(existsSync) || '';
}

// ---------- 参数 ----------
function arg(name, fallback = '') {
  // 两种写法都吃：`--roomId 123` 与 `--roomId=123`（manifest 的 cmd 模板写等号那种）
  const kv = process.argv.find((a) => a.startsWith(`--${name}=`));
  if (kv) return kv.slice(name.length + 3);
  const i = process.argv.indexOf('--' + name);
  return i > 0 && process.argv[i + 1] ? process.argv[i + 1] : fallback;
}
const ROOM = arg('roomId');
// 家的地址（控制端口）：--home 优先，否则用配置默认值
const HOME = arg('home', 'http://127.0.0.1:7390');
const SESSION = arg('session', '');
const BATCH = Number(arg('batch', '20')) || 20;
const FLUSH_MS = Number(arg('flush-ms', '100')) || 100;
const PROFILE = resolve(arg('profile', CFG.browserProfile).replace(/^~/, homedir()));
const PORT = Number(arg('cdp-port', String(CFG.cdpPort)));
const HEADLESS = process.argv.includes('--headless');
const POLL_MS = Number(arg('poll', String(CFG.pollMs)));
const KEEP_LOGIN = !process.argv.includes('--no-keep-login');

if (!ROOM) {
  console.error('缺少直播间号：node combine.mjs --mode=danmaku --roomId=460957224524 --home=http://127.0.0.1:7390');
  console.error('房间号怎么找：打开 https://live.douyin.com/ 点进任意直播间');
  console.error('              地址栏 live.douyin.com/ 后面那串数字就是');
  process.exit(1);
}

const CHROME = process.env.CHROME_BIN || findChrome();

if (!CHROME) {
  console.error('找不到 Chrome / Edge / Chromium。');
  console.error('用 CHROME_BIN 环境变量指定可执行文件。');
  process.exit(1);
}

mkdirSync(PROFILE, { recursive: true });

// ---------- 启动 Chrome ----------
console.log(`[danmaku] 启动 Chrome，profile=${PROFILE}`);
const chromeArgs = [
  `--user-data-dir=${PROFILE}`,
  `--remote-debugging-port=${PORT}`,
  '--no-first-run',
  '--no-default-browser-check',
  '--disable-crashpad',
  '--autoplay-policy=no-user-gesture-required',
  // 关掉遮挡检测：窗口被移到屏幕外或被盖住时仍然渲染，DOM 才不会停更
  '--disable-features=WebContentsOcclusion',
  // 本机 Chrome 的 seatbelt sandbox 在某些环境下会初始化失败并整个退出，
  // 关掉它。只影响这个独立 profile，不影响你日常用的 Chrome。
  '--no-sandbox',
];
if (HEADLESS) {
  chromeArgs.push('--headless=new', '--disable-gpu');
} else {
  // 非无头：窗口挪到屏幕外。抖音对无头有检测，有头才拿得到聊天区。
  chromeArgs.push('--window-position=3600,400', '--window-size=640,900');
}
chromeArgs.push('about:blank');

const chrome = spawn(CHROME, chromeArgs, { stdio: 'ignore', detached: false });
chrome.on('exit', (c) => {
  console.log(`[danmaku] Chrome 退出 code=${c}`);
  process.exit(0);
});

// ---------- CDP 工具 ----------
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function waitForCdp(timeoutMs = 20000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      const r = await fetch(`http://127.0.0.1:${PORT}/json/version`);
      if (r.ok) return await r.json();
    } catch {}
    await sleep(300);
  }
  throw new Error('CDP 端口没起来，Chrome 可能启动失败');
}

function makeCdp(ws) {
  let seq = 0;
  const pending = new Map();
  ws.addEventListener('message', (e) => {
    let msg;
    try { msg = JSON.parse(e.data); } catch { return; }
    if (msg.id && pending.has(msg.id)) {
      const { res, rej } = pending.get(msg.id);
      pending.delete(msg.id);
      msg.error ? rej(new Error(JSON.stringify(msg.error))) : res(msg.result);
    }
  });
  return (method, params = {}) =>
    new Promise((res, rej) => {
      const id = ++seq;
      pending.set(id, { res, rej });
      ws.send(JSON.stringify({ id, method, params }));
      setTimeout(() => {
        if (pending.has(id)) { pending.delete(id); rej(new Error('CDP 超时 ' + method)); }
      }, 15000);
    });
}

async function openTab(url) {
  const r = await fetch(
    `http://127.0.0.1:${PORT}/json/new?${encodeURIComponent(url)}`,
    { method: 'PUT' },
  );
  if (!r.ok) throw new Error('打不开标签页：' + r.status);
  return r.json();
}

// ---------- 注入页面的采集函数 ----------
/**
 * 在页面里跑。返回本次看到的所有消息（带 data-id 用于去重）。
 * DOM 结构（2026-12 实测）：
 *   容器  .webcast-chatroom___list
 *   条目  .webcast-chatroom___item      带 data-id
 *   昵称  .v8LY0gZF                    弹幕里带尾随「：」
 *   正文  .cL385mHb / .webcast-chatroom___content-with-emoji-text
 *   进场  class 含 webcast-chatroom___bottom_message，文本形如「张三 来了」
 */
const COLLECT_JS = `(() => {
  // 实测：.webcast-chatroom___item 里只有极少数带 data-id（进场这类），
  // 普通弹幕没有稳定 id。所以给首见的元素打一个自增标记，靠它去重。
  // 标记挂在元素上，元素在 DOM 里存活期间一直有效；被移除后自然回收。
  window.__dshSeq = window.__dshSeq || 0;
  const items = [...document.querySelectorAll('.webcast-chatroom___item')];
  const out = [];
  for (const it of items) {
    let id = it.getAttribute('data-id');
    if (!id) {
      id = it.getAttribute('data-dsh-id');
      if (!id) {
        id = 'gen-' + (++window.__dshSeq);
        it.setAttribute('data-dsh-id', id);
      }
    }
    const cls = String(it.className);
    const nickEl = it.querySelector('.v8LY0gZF');
    const bodyEl =
      it.querySelector('.cL385mHb') ||
      it.querySelector('.webcast-chatroom___content-with-emoji-text');

    let nick = nickEl ? nickEl.textContent.trim() : '';
    let text = bodyEl ? bodyEl.textContent.trim() : '';
    let kind = 'chat';

    if (/bottom_message/.test(cls)) {
      // 进场 / 关注：整条文本就是「XXX 来了」
      if (!text) {
        const raw = it.innerText.replace(/\\s+/g, ' ').trim();
        const m = raw.match(/^(.*?)\\s*(来了|关注了主播|加入了直播间|离开了)$/);
        if (m) { nick = m[1].trim(); text = m[2]; }
        else { nick = raw; text = ''; }
      }
      if (/来了/.test(it.innerText)) kind = 'enter';
      else if (/点赞了/.test(it.innerText)) kind = 'like';
      else if (/关注了/.test(it.innerText)) kind = 'follow';
      else kind = 'system';
    } else if (!nickEl && !bodyEl) {
      // 无昵称无正文：房间公告、欢迎语之类
      text = it.innerText.replace(/\\s+/g, ' ').trim();
      if (!text) continue;
      kind = 'system';
    }

    nick = nick.replace(/[：:]\\s*$/, '').trim();
    out.push({ id, kind, nick, text, ts: Date.now() });
  }
  return JSON.stringify(out);
})()`;

// ---------- 主流程 ----------
const ver = await waitForCdp();
console.log(`[danmaku] Chrome ${ver.Browser}`);

const tab = await openTab(`https://live.douyin.com/${ROOM}`);
console.log(`[danmaku] 打开直播间 ${ROOM}`);

const ws = new WebSocket(tab.webSocketDebuggerUrl);
await new Promise((r, j) => {
  ws.addEventListener('open', r, { once: true });
  ws.addEventListener('error', j, { once: true });
});
const cdp = makeCdp(ws);
await cdp('Runtime.enable');
await cdp('Page.enable');

// 等聊天区出现（最多 90 秒；需要登录时会更久）
console.log('[danmaku] 等聊天区就绪…（需要登录会在浏览器窗口里提示）');
let ready = false;
const deadline = Date.now() + 90_000;
while (Date.now() < deadline) {
  await sleep(1500);
  try {
    const r = await cdp('Runtime.evaluate', {
      expression: `document.querySelectorAll('.webcast-chatroom___item').length`,
      returnByValue: true,
    });
    const n = r.result?.value ?? 0;
    if (n > 0) { ready = true; console.log(`[danmaku] 聊天区已就绪，当前 ${n} 条`); break; }
  } catch {}
}
if (!ready) {
  console.warn('[danmaku] 90 秒内没看到聊天区。可能是：房间没在直播 / 需要登录 / 页面结构变了。');
  console.warn('[danmaku] 继续运行，一旦有消息就会开始转发。');
}

// ---------- 上报层：批量 + 重试（只走 /funlive/home/events 一条写路径）----------
const poster = new Poster({ home: HOME, session: SESSION, batch: BATCH, flushMs: FLUSH_MS });
const dedupe = new DedupeWindow(20000);
let riskStopped = false;
let sent = 0;

/** 风控命中：停写平台事件 + 写一条 system（source.offline）。家不管平台规则。 */
async function onRiskSignal(signal) {
  if (riskStopped) return;
  riskStopped = true;
  console.error(`[danmaku] 风控命中（${String(signal).slice(0, 60)}）：停止上报平台事件，写 system: source.offline`);
  const dropped = poster.stopWrite();       // 之后 add 只收 system（buf + retry 一起丢）
  if (dropped) console.error(`[danmaku] 丢弃平台事件 ${dropped} 条（buf + retry）`);
  poster.add(systemEvent('source.offline', { room: ROOM }));
  await poster.kick();                      // 停写后只发 system 那一条（同 poster.mjs 的 kick 语义）
  console.error(`[danmaku] status=${JSON.stringify({ state: 'offline', room: ROOM, sent, ...poster.stats() })}`);
}

// ---------- 轮询 ----------
const seen = new Set();

async function tick() {
  let payload;
  try {
    const r = await cdp('Runtime.evaluate', {
      expression: COLLECT_JS,
      returnByValue: true,
      awaitPromise: false,
    });
    if (r?.result?.value) payload = JSON.parse(r.result.value);
  } catch (e) {
    console.warn('[danmaku] 取 DOM 失败：', e.message);
    return;
  }
  if (!payload) return;

  const fresh = [];
  for (const m of payload) {
    if (seen.has(m.id)) continue;
    seen.add(m.id);
    fresh.push(m);
  }
  // 控制去重集合大小，避免长跑内存涨
  if (seen.size > 4000) {
    const keep = [...seen].slice(-1500);
    seen.clear();
    for (const k of keep) seen.add(k);
  }

  for (const m of fresh) {
    // DOM 轮出的 text 也是风控落地页 / 验证码提示 → 停写（跟 ws 那条路同一套信号）
    if (isRiskSignal(m.text)) { onRiskSignal(m.text); continue; }
    if (!m.kind && !m.nick && !m.text) continue;
    // 风控停写之后平台事件不再上报（system 事件内部放行）
    if (riskStopped && m.kind !== 'system') continue;
    // DOM 里没有 uid（只有昵称）：uid 用昵称占位，规范化在 normalize 里统一做
    const evt = normalize(m.kind, {
      user: { id: '', nickName: m.nick }, content: m.text, ts: m.ts,
    }, { room: ROOM, ts: m.ts, msgId: `dom-${m.id}@${m.ts}` });
    if (!evt) continue;         // 未知 kind（DOM 的 system 那类）不入事件流
    if (dedupe.dup(evt.id)) continue;
    if (poster.add(evt)) {
      sent++;
      const tag = evt.kind === 'enter' ? '[进场] ' : '';
      console.log(`${tag}${evt.user.name}：${evt.text}`);
    }
  }
  // 第一次跑时把已有历史标记为已读，避免一上来刷屏
  if (!tick.seeded) {
    tick.seeded = true;
    console.log(`[danmaku] 已跳过 ${payload.length} 条历史消息`);
  }
}

// 首轮只做基线：把当前已有的全部记进 seen，不转发
try {
  const r = await cdp('Runtime.evaluate', {
    expression: COLLECT_JS, returnByValue: true, awaitPromise: false,
  });
  const init = r?.result?.value ? JSON.parse(r.result.value) : [];
  for (const m of init) seen.add(m.id);
  console.log(`[danmaku] 基线 ${init.length} 条，之后只转发新消息`);
} catch {}

tick.seeded = true;

while (true) {
  await tick();
  await sleep(POLL_MS);
}

// 优雅退出
async function shutdown(tag) {
  console.error(`\n[danmaku] ${tag}：共发 ${sent} 条，`
    + `家收 ${poster.accepted}（dups ${poster.dups}），拒收 ${poster.rejected}，失败 ${poster.failed} 次`);
  console.error(`[danmaku] status=${JSON.stringify({ state: riskStopped ? 'offline' : 'stopped', room: ROOM, sent, ...poster.stats() })}`);
  try { await poster.close(); } catch {}
  try { chrome.kill(); } catch {}
  process.exit(0);
}
process.on('SIGINT', () => shutdown('收到退出'));
process.on('SIGTERM', () => shutdown('收到退出'));
