#!/usr/bin/env node
/**
 * 抖音采集器（CDP 截 WebSocket 方案 · A6 对接家）
 * ==========================================================================
 *
 * 独立进程、自己一份代码（不 import 家/舞台：架构 §4.1）。它只做三件事：
 *   1. 平台协议 → **规范事件**（平台字段不出采集器：diamondCount → gift.valueYuan）
 *   2. 生成稳定 id（平台 msg_id 优先；没有就 platform:room:kind:uid:ts:指纹）
 *   3. 批量 + 重试上报到 `POST /home/events`；风控命中自己停写并写 `system` 事件
 *
 * **不做聚合**（聚合是家读侧的工具 A3）；**不知道舞台存在** —— 舞台没开、
 * 直播没开，照样把事件记进家。
 *
 * 原理：自己起一个 Chrome 打开直播间，用 CDP 的
 *   Network.webSocketFrameReceived 被动监听直播间 WebSocket 帧。
 * 帧是 PushFrame(protobuf) + gzip 压缩的 Response，解出里面的
 *   WebcastGiftMessage / WebcastChatMessage / WebcastMemberMessage / ...
 * 礼物消息里自带 GiftStruct.diamondCount（钻石数），这就是礼物大小。
 *
 * 为什么不自己签名连 WebSocket（B 方案）：签名会随抖音改版失效，且属逆向。
 * 为什么不用代理（C 方案）：要装证书、改系统代理。
 * 这里让真实浏览器完成握手，我们只读它已经建好的连接。
 *
 * 关键限制：
 *   - 礼物消息需要登录（抖音对未登录只推打码的弹幕，不推礼物）
 *   - 这个 Chrome 必须保持可见（无头模式抖音不推完整数据）
 *
 * 用法：
 *   node combine.mjs --mode=ws --roomId=460957224524 --home=http://127.0.0.1:7390 --profile=<dir>/browser
 *
 * 首次会弹出 Chrome 让你登录抖音；cookie 存在 --profile 目录里（采集器自己的资产）。
 */

import { spawn } from 'node:child_process';
import { existsSync, mkdirSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { homedir } from 'node:os';
import { fileURLToPath } from 'node:url';
import { gunzipSync } from 'node:zlib';
import { createRequire } from 'node:module';
import { normalize, systemEvent, isRiskSignal, DedupeWindow } from './events.mjs';
import { Poster } from './poster.mjs';

const require = createRequire(import.meta.url);
const protobuf = require('protobufjs');

const HERE = dirname(fileURLToPath(import.meta.url));

// ---------- 配置 ----------
// 没有本地配置文件：所有参数都由控制面按 manifest 的 cmd 模板显式传进来
// （`--roomId=` / `--home=` / `--profile=` / `--cdp-port=`）。这里只留进程级默认值。
//
// browserProfile 是**基于本文件位置**算出来的绝对路径，不能用相对路径：
// `resolve('browser')` 认的是 process.cwd()，换个目录启动就落到别处去了。
// 家启动时会注入 `--profile={dataDir}/browser`（DATA_ROOT/douyin-live-chrome-collector/browser），
// 这里只兜底手动启动：登录态落组件包自己的 `browser/`。
const CFG = {
  cdpPort: 9227,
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
  // 两种写法都吃：`--roomId 123` 与 `--roomId=123`（manifest 的 cmd 模板写等号那种：
  // 空值整项丢掉，不会把 `--roomId` 晾在那儿吃下一个参数）
  const kv = process.argv.find(a => a.startsWith(`--${name}=`));
  if (kv) return kv.slice(name.length + 3);
  const i = process.argv.indexOf('--' + name);
  return i > 0 && process.argv[i + 1] ? process.argv[i + 1] : fallback;
}

const ROOM = arg('roomId');
// 家的地址（控制端口）：--home 优先，否则用配置默认值
const HOME = arg('home', 'http://127.0.0.1:7390');
const SESSION = arg('session', '');
const PROFILE = resolve(arg('profile', CFG.browserProfile).replace(/^~/, homedir()));
const CDP_PORT = Number(arg('cdp-port', String(CFG.cdpPort || 9227)));
const BATCH = Number(arg('batch', '20')) || 20;
const FLUSH_MS = Number(arg('flush-ms', '100')) || 100;
const CHROME = process.env.CHROME_BIN || findChrome();

if (!ROOM) {
  console.error('缺少直播间号：node combine.mjs --mode=ws --roomId=<房间号> --home=http://127.0.0.1:7390');
  process.exit(1);
}
if (!CHROME) {
  console.error('找不到 Chrome/Edge。用 CHROME_BIN 环境变量指定可执行文件。');
  process.exit(1);
}

// ---------- 上报层：批量 + 重试（只走 /home/events 一条写路径）----------
const poster = new Poster({ home: HOME, session: SESSION, batch: BATCH, flushMs: FLUSH_MS });
// 幂等：平台重发 / 断线补读造成的真重复，在采集器这边按 id 先挡一次（家再兜底）
const dedupe = new DedupeWindow(20000);
const counts = { emitted: 0, dup: 0, risky: 0, frames: 0 };

/** 采到一条规范事件 → 去重 → 交给上报层。 */
function emit(evt) {
  if (!evt) return;
  if (evt.kind !== 'system' && dedupe.dup(evt.id)) { counts.dup++; return; }
  if (poster.add(evt)) {
    counts.emitted++;
    console.log(`[douyin] ${evt.kind} ${evt.user?.name || ''} ${evt.text || ''}`.trim());
  }
}

// ---------- 风控：命中就自己停写 ----------
let riskStopped = false;

/**
 * 风控命中：停写平台事件 + 写一条 system 事件（source.offline），控制台能看到。
 * 家不管平台规则 —— 停不停是采集器自己说了算（架构 §4.1）。
 */
async function onRiskSignal(signal) {
  if (riskStopped) return;
  riskStopped = true;
  counts.risky++;
  console.error(`[douyin] 风控命中（${signal}）：停止上报平台事件，写 system: source.offline`);
  const dropped = poster.stopWrite();       // 之后 add 只收 system
  const offline = systemEvent('source.offline', { room: ROOM });
  if (dropped) console.error(`[douyin] 丢弃平台事件 ${dropped} 条（buf + retry，在途那批不算）`);
  poster.add(offline);                      // system 事件走同一套批量上报
  await poster.kick();                      // 立刻落地（控制台要能看到状态）
  // 状态也在控制台日志里能看到（procman 收 stderr/stdout）：把 status 打一行
  console.error(`[douyin] status=${JSON.stringify({ state: 'offline', reason: String(signal), room: ROOM, ...counts, ...poster.stats() })}`);
}

// ---------- protobuf 加载 ----------
const protoRoot = protobuf.loadSync(join(HERE, 'douyin.proto.json'));
const T = {
  PushFrame: protoRoot.lookupType('douyin.PushFrame'),
  Response: protoRoot.lookupType('douyin.Response'),
  GiftMessage: protoRoot.lookupType('douyin.GiftMessage'),
  ChatMessage: protoRoot.lookupType('douyin.ChatMessage'),
  LikeMessage: protoRoot.lookupType('douyin.LikeMessage'),
  MemberMessage: protoRoot.lookupType('douyin.MemberMessage'),
  SocialMessage: protoRoot.lookupType('douyin.SocialMessage'),
};

// ---------- 启动 Chrome（单个常驻实例）----------
mkdirSync(PROFILE, { recursive: true });
console.log(`[douyin] 启动 Chrome（单实例，profile=${PROFILE}）`);
const chromeArgs = [
  `--user-data-dir=${PROFILE}`,
  `--remote-debugging-port=${CDP_PORT}`,
  '--no-first-run', '--no-default-browser-check', '--disable-crashpad',
  '--autoplay-policy=no-user-gesture-required',
  '--disable-features=WebContentsOcclusion',
  '--no-sandbox',
  '--window-position=3600,400', '--window-size=640,900',
  `https://live.douyin.com/${ROOM}`,
];
const chrome = spawn(CHROME, chromeArgs, { stdio: 'ignore' });
chrome.on('exit', (c) => {
  // 复用已有实例时，新 spawn 的进程会立即 exit(0)，但旧实例（登录态）还在、端口还通。
  // 所以不能一 exit 就退。改为：等 2 秒后探测端口，端口真的不通才退出。
  console.log(`[douyin] spawn 的 Chrome 进程退出 code=${c}（可能是复用了已有实例，稍后探测）`);
  setTimeout(async () => {
    try {
      const r = await fetch(`http://127.0.0.1:${CDP_PORT}/json/version`);
      if (r.ok) { console.log('[douyin] 已有 Chrome 实例仍存活，继续使用'); return; }
    } catch {}
    console.log('[douyin] 端口不通，Chrome 确实退出了');
    process.exit(0);
  }, 2000);
});

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function waitForCdp(timeoutMs = 20000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      const r = await fetch(`http://127.0.0.1:${CDP_PORT}/json/version`);
      if (r.ok) return;
    } catch {}
    await sleep(300);
  }
  throw new Error('CDP 端口没起来');
}

function makeCdp(ws) {
  let seq = 0;
  const pending = new Map();
  ws.addEventListener('message', (e) => {
    let m; try { m = JSON.parse(e.data); } catch { return; }
    if (m.id && pending.has(m.id)) {
      const { res, rej } = pending.get(m.id);
      pending.delete(m.id);
      m.error ? rej(new Error(JSON.stringify(m.error))) : res(m.result);
    }
  });
  return (method, params = {}) => new Promise((res, rej) => {
    const id = ++seq;
    pending.set(id, { res, rej });
    ws.send(JSON.stringify({ id, method, params }));
    setTimeout(() => { if (pending.has(id)) { pending.delete(id); rej(new Error('CDP 超时 ' + method)); } }, 15000);
  });
}

// ---------- 解码 ----------
function decodeMessages(buf) {
  // PushFrame 解包：找 field 8 (payload, wiretype 2)
  let payload = null;
  let i = 0;
  while (i < buf.length) {
    const tag = buf[i]; i++;
    const field = tag >> 3, wire = tag & 7;
    if (wire === 0) { while (buf[i] & 0x80) i++; i++; }
    else if (wire === 2) {
      let len = 0, shift = 0;
      while (true) { const b = buf[i++]; len |= (b & 0x7f) << shift; shift += 7; if (!(b & 0x80)) break; }
      if (field === 8) { payload = buf.slice(i, i + len); break; }
      i += len;
    } else if (wire === 5) i += 4;
    else if (wire === 1) i += 8;
    else break;
  }
  if (!payload) return [];
  const decompressed = gunzipSync(payload);
  const response = T.Response.decode(decompressed);
  return response.messagesList || [];
}

// ---------- 一条平台消息 → 一条规范事件 ----------
function handleMessage(msg) {
  const method = msg.method;
  if (typeof method !== 'string') return;
  if (!method.startsWith('Webcast')) return;

  const ts = Date.now();

  try {
    // 平台 msg_id 优先（稳定 id 的来源）。Common 是**解码后消息体里的字段**
    // （msg.payload 里），不是外层 Message 的 —— 外层只有 method/payload。
    // 拿不到就留空 → 落到合成 id `platform:room:uid:ts:指纹`，不算出 `douyin:undefined`。
    if (method === 'WebcastGiftMessage') {
      const g = T.GiftMessage.decode(msg.payload);
      const msgId = g.common?.msgId || '';
      // 连击：抖音一波连击会发 repeatEnd=0（进行中）和 repeatEnd=1（结束）两条。
      // 只转发「结束」那条（协议解码级别的幂等，架构 §3.4 保留的两件之一）；
      // 没有 repeatEnd 字段（单发礼物 / 老消息）照常转发。
      if (g.repeatEnd === 0) return;
      const user = g.user || {};
      const gift = g.gift || {};
      emit(normalize('gift', {
        user: { id: user.id, nickName: user.nickName },
        giftName: gift.name || '礼物',
        diamondCount: gift.diamondCount || 0,
        comboCount: g.comboCount || g.repeatCount || 1,
        ts,
      }, { room: ROOM, ts, msgId }));
      console.log(`[douyin] ${user.nickName} 送 ${gift.name} ×${g.comboCount || g.repeatCount || 1}（${(Number(gift.diamondCount || 0) / 10).toFixed(1)} 元）`);
    } else if (method === 'WebcastMemberMessage') {
      const m = T.MemberMessage.decode(msg.payload);
      const msgId = m.common?.msgId || '';
      const user = m.user || {};
      emit(normalize('enter', { user: { id: user.id, nickName: user.nickName }, ts },
        { room: ROOM, ts, msgId }));
    } else if (method === 'WebcastChatMessage') {
      const c = T.ChatMessage.decode(msg.payload);
      const msgId = c.common?.msgId || '';
      const user = c.user || {};
      emit(normalize('chat', { user: { id: user.id, nickName: user.nickName }, content: c.content || '', ts },
        { room: ROOM, ts, msgId }));
    } else if (method === 'WebcastSocialMessage') {
      const s = T.SocialMessage.decode(msg.payload);
      const msgId = s.common?.msgId || '';
      const user = s.user || {};
      emit(normalize('follow', { user: { id: user.id, nickName: user.nickName }, ts },
        { room: ROOM, ts, msgId }));
    } else if (method === 'WebcastLikeMessage') {
      const l = T.LikeMessage.decode(msg.payload);
      const msgId = l.common?.msgId || '';
      const user = l.user || {};
      emit(normalize('like', { user: { id: user.id, nickName: user.nickName }, ts },
        { room: ROOM, ts, msgId }));
    }
  } catch (e) {
    // 某个字段解码失败，不影响其他消息
  }
}

// ---------- 主流程 ----------
await waitForCdp();

// Chrome 启动时已直接打开直播间 URL 作为初始页，这里复用那个标签，
// 不再 json/new 开新标签（避免多出一个空白页）。
const targetUrl = `https://live.douyin.com/${ROOM}`;
let tab = null;
for (let i = 0; i < 20; i++) {
  const list = await fetch(`http://127.0.0.1:${CDP_PORT}/json`).then(r => r.json());
  // 找直播间页签；找不到就用第一个 page
  tab = list.find(t => t.type === 'page' && (t.url || '').includes('live.douyin.com'))
     || list.find(t => t.type === 'page');
  if (tab) break;
  await sleep(300);
}
if (!tab) {
  // 兜底：真没有就开一个
  const tabResp = await fetch(`http://127.0.0.1:${CDP_PORT}/json/new?${encodeURIComponent(targetUrl)}`, { method: 'PUT' });
  tab = await tabResp.json();
}
// 如果找到的 tab 不是直播间（比如是空首页），导航过去
if (!(tab.url || '').includes('live.douyin.com')) {
  tab.__navigate = targetUrl;
}
console.log(`[douyin] 打开直播间 ${ROOM}`);

const ws = new WebSocket(tab.webSocketDebuggerUrl);
await new Promise((r, j) => { ws.addEventListener('open', r, { once: true }); ws.addEventListener('error', j, { once: true }); });
const cdp = makeCdp(ws);
if (tab.__navigate) {
  await cdp('Page.enable');
  await cdp('Page.navigate', { url: tab.__navigate });
  delete tab.__navigate;
}
await cdp('Network.enable');

ws.addEventListener('message', (e) => {
  let m; try { m = JSON.parse(e.data); } catch { return; }

  // 风控信号不一定在 WS 帧里：页面响应/网络事件里的错误文案也要认
  if (m.method === 'Network.responseReceived') {
    const st = m.params?.response?.status;
    if (st === 412 || st === 403) onRiskSignal(`HTTP ${st}`);
    return;
  }
  if (m.method !== 'Network.webSocketFrameReceived') return;
  const pd = m.params.response?.payloadData;
  if (!pd) return;
  // 只有 opcode=2（二进制）才可能含 protobuf
  if (m.params.response.opcode !== 2) {
    if (isRiskSignal(pd)) onRiskSignal(pd);
    return;
  }
  const buf = Buffer.from(pd, 'base64');
  counts.frames++;
  try {
    const messages = decodeMessages(buf);
    for (const msg of messages) {
      // 平台的错误帧（风控码 / 验证码文案）→ 停写
      const riskSig = [msg.method, msg.payload?.toString?.('utf8')].find(x => isRiskSignal(x));
      if (riskSig) { onRiskSignal(riskSig); return; }
      handleMessage(msg);
    }
  } catch (err) {
    // gzip 失败或 proto 不匹配，跳过
  }
});

console.log(`[douyin] 监听中……（礼物/弹幕/进场/关注/点赞 → 规范事件 → POST ${HOME}/home/events）`);
console.log('[douyin] 提示：需要登录抖音才能收到礼物消息。窗口在屏幕外，但别关闭。');

async function shutdown(tag) {
  console.error(`\n[douyin] ${tag}：共 ${counts.frames} 帧 → 发 ${counts.emitted} 条，去重 ${counts.dup} 条，`
    + `家收 ${poster.accepted} 条（dups ${poster.dups}），拒收 ${poster.rejected}，失败 ${poster.failed} 次，风控 ${counts.risky} 次`);
  try { await poster.close(); } catch {}
  console.error(`[douyin] status=${JSON.stringify({ state: riskStopped ? 'offline' : 'stopped', room: ROOM, ...counts, ...poster.stats() })}`);
  try { chrome.kill(); } catch {}
  process.exit(0);
}
process.on('SIGINT', () => shutdown('收到退出'));
process.on('SIGTERM', () => shutdown('收到退出'));
