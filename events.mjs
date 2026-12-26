// 抖音采集器 · 规范事件（A6）
// =============================================================================
// 采集器只做三件事（架构 §4.1）：
//   1. 平台协议 → 规范事件字段（**翻译，不做取舍**）
//   2. 生成稳定 id（平台 msg_id 优先；没有就 platform:room:uid:ts:指纹）
//   3. 批量 + 重试上报到 POST /funlive/home/events；风控命中自己停写并写 system 事件
//
// 不做聚合（聚合是家读侧的事 A3）、不推理、不回复、不知道舞台存在。
// 平台字段不出这个文件：抖音的 diamondCount 在这里就翻译成 gift.valueYuan。
// 规范化是**纯函数**：不读时钟、不发网络 —— 自测可以拿固定输入跑（test_events.mjs）。
// =============================================================================

import { createHash } from 'node:crypto';

export const PLATFORM = 'douyin';

// 抖音 10 钻石 ≈ 1 元（近似值，只用于「礼物大小」量级判断，不做账）
export const DIAMOND_PER_YUAN = 10;

// 平台风控信号（错误码 / 错误文案）。命中即停写，不再上报平台事件。
// -352 -412 是抖音风控码；「验证码」是登录态被要求过验证时页面上的文案。
const RISK_TEXT_RE = /(风控|滑块验证|验证码|captcha|\-352|\-412|被挤下线)/i;

/** 昵称清洗：去控制字符/零宽字符，只剩符号或空 → 「观众」，超长截断。 */
export function cleanNick(name) {
  if (!name) return '观众';
  let s = String(name)
    .replace(/[\u0000-\u001f\u007f-\u009f\u200b-\u200f\u2028-\u202f\u2060-\u206f\ufeff]/g, '')
    .replace(/[\u00ad\u061c\u180e]/g, '')
    .trim();
  if (!s || !/[\p{L}\p{N}\u4e00-\u9fff]/u.test(s)) return '观众';
  if (s.length > 24) s = s.slice(0, 24);
  return s;
}

/** 内容指纹：kind|uid|text|礼物名:数量 的 sha1 前 12 位（不含 ts）。 */
export function fingerprint(kind, uid, text, gift) {
  const g = gift ? `${gift.name}:${gift.count}` : '';
  return createHash('sha1').update([kind, uid || '', text || '', g].join('\x1f'), 'utf8').digest('hex').slice(0, 12);
}

/**
 * 规范事件 id：平台 msg_id 优先；没有就合成 `platform:room:uid:ts:指纹`
 * （架构 §3.4 / §4.1 的写法。指纹 = `kind|uid|text|礼物名:数量` 的 sha1 前 12 位，
 *   **kind 在指纹里**，所以同 uid 同 ms 的 chat 与 like 不会撞 ——
 *   同一条消息重连补读算出同一个值）。
 */
export function eventId({ msgId, room, kind, uid, ts, text, gift }) {
  if (msgId) return `${PLATFORM}:${msgId}`;
  return `${PLATFORM}:${room}:${uid || 'anon'}:${ts}:${fingerprint(kind, uid, text, gift)}`;
}

/** 规范事件 user 对象（缺字段按匿名观众）。 */
export function normUser(raw) {
  const u = raw || {};
  const uid = String(u.id ?? u.uid ?? '');
  return {
    uid,
    name: cleanNick(u.nickName ?? u.name ?? u.nick),
    masked: false,
    guardLevel: 0,
    isAdmin: false,
  };
}

function baseEvent(kind, { room, ts, user, text, msgId }) {
  const t = Number(ts) || 0;
  const e = {
    id: '',
    kind,
    platform: PLATFORM,
    ts: t,
    user: normUser(user),
    text: text == null ? '' : String(text),
  };
  e.id = eventId({ msgId, room, kind, uid: e.user.uid, ts: t, text: e.text });
  return e;
}

/** 抖音平台私有字段 → 规范字段（纯翻译，不取舍）。 */
export function normalize(kind, raw, { room, ts, msgId }) {
  const t = Number(raw?.ts ?? ts) || 0;
  const common = { room, ts: t, msgId, user: raw?.user };
  switch (kind) {
    case 'chat':
      return baseEvent('chat', { ...common, text: raw?.content });
    case 'enter':
      return baseEvent('enter', { ...common, text: '来了' });
    case 'follow':
      return baseEvent('follow', { ...common, text: '关注了' });
    case 'like':
      return baseEvent('like', { ...common, text: '点赞' });
    case 'gift': {
      const e = baseEvent('gift', { ...common, text: '' });
      const count = Number(raw?.comboCount ?? raw?.repeatCount ?? 1) || 1;
      const diamond = Number(raw?.diamondCount || 0);
      e.gift = {
        name: raw?.giftName || '礼物',
        count,
        valueYuan: Math.round((diamond / DIAMOND_PER_YUAN) * 100) / 100,
      };
      // id 要把赠礼名/数量算进去：无 msg_id 时同一 user 同一 ms 送两样礼不能撞
      e.id = eventId({ msgId, room, kind: 'gift', uid: e.user.uid, ts: e.ts, text: e.text, gift: e.gift });
      return e;
    }
    default:
      return null;
  }
}

/** 会话信号 → system（掉线/风控）。text 里放一句人话。 */
export function systemEvent(text, { room, ts } = {}) {
  const t = Number(ts) || Date.now();
  const e = baseEvent('system', { room, ts: t, msgId: '', user: null, text });
  // 会话信号的 user 固定是 system：uid 给 'system'（不是空串），
  // 否则合成 id 里 uid 段是空的（`douyin:room:system::ts:xx`），别让上游读 uid 拿到空
  e.user.uid = 'system';
  e.user.name = 'system';
  e.id = eventId({ room, kind: 'system', uid: 'system', ts: t, text: e.text });
  return e;
}

// ---------- 风控信号 ----------

/** 这条平台消息/错误是不是风控信号（-352 / -412 / 验证码）。 */
export function isRiskSignal(signal) {
  if (signal == null) return false;
  if (typeof signal === 'number') return signal === -352 || signal === -412;
  const s = String(signal);
  if (s === '-352' || s === '-412') return true;
  return RISK_TEXT_RE.test(s);
}

// ---------- 幂等：去重窗口 ----------

/**
 * 按 id 去重（平台重发 / 断线补读造成的真重复，架构 §3.4 保留的两件幂等之一）。
 * 有界 FIFO 窗口（默认 20k 条，与家的去重窗口同量级；家兜底）。
 */
export class DedupeWindow {
  constructor(limit = 20000) {
    this.limit = limit;
    this.seen = new Set();
  }
  /** 见过返回 true；首次见返回 false 并记下。 */
  dup(id) {
    if (this.seen.has(id)) return true;
    this.seen.add(id);
    if (this.seen.size > this.limit) {
      const drop = this.seen.size - this.limit;
      let i = 0;
      for (const k of this.seen) {
        if (i++ >= drop) break;
        this.seen.delete(k);
      }
    }
    return false;
  }
}
