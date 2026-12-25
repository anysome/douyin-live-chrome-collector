#!/usr/bin/env node
// 抖音采集器 · 规范事件自测：node --test tests/test_events.mjs
// 不依赖 Chrome / protobufjs / 网络。
import assert from 'node:assert/strict';
import {
  normalize, systemEvent, eventId, cleanNick, isRiskSignal, DedupeWindow, fingerprint, PLATFORM,
} from '../events.mjs';

const ctx = { room: '460957224524', ts: 1742000000123 };

// 1. chat：规范字段 + 必填三件套 + 平台字段不出采集器
{
  const e = normalize('chat', { user: { id: '123', nickName: '小王' }, content: '你好' }, { ...ctx, msgId: 'm-1' });
  assert.equal(e.kind, 'chat');
  assert.equal(e.platform, 'douyin');
  assert.equal(e.id, 'douyin:m-1', '平台 msg_id 优先');
  assert.equal(e.ts, ctx.ts);
  assert.equal(e.text, '你好');
  assert.deepEqual(e.user, { uid: '123', name: '小王', masked: false, guardLevel: 0, isAdmin: false });
  // 平台私有字段不能出现：content / nickName / diamondCount 都不是规范字段
  assert.ok(!('content' in e) && !('nickName' in e), Object.keys(e).join(','));
  assert.ok(!('diamondCount' in e));
  assert.ok(e.id && e.kind && e.ts, 'id/kind/ts 三件套');
}

// 2. gift：diamondCount → gift.valueYuan，comboCount → gift.count
{
  const e = normalize('gift', {
    user: { id: '123', nickName: '土豪' }, giftName: '小心心', diamondCount: 10, comboCount: 10,
  }, ctx);
  assert.equal(e.kind, 'gift');
  assert.deepEqual(e.gift, { name: '小心心', count: 10, valueYuan: 1 });
  assert.ok(!('diamondCount' in e) && !('comboCount' in e));
  // 0 钻礼物：valueYuan 0（不 NaN）
  const e0 = normalize('gift', { user: { id: '1', nickName: 'a' }, giftName: 'x', diamondCount: 0 }, ctx);
  assert.equal(e0.gift.valueYuan, 0);
  assert.equal(e0.gift.count, 1);
}

// 3. 无 msg_id → 合成稳定 id（重连补读算同一个值）
{
  const raw = { user: { id: '9', nickName: 'a' }, content: '哈' };
  const a = normalize('chat', raw, ctx);
  const b = normalize('chat', raw, ctx);
  assert.equal(a.id, b.id, '同一条消息两次算出同一个 id');
  // 形状：platform:room:uid:ts:指纹（架构 §3.4 / §4.1）
  assert.ok(a.id.startsWith('douyin:460957224524:9:1742000000123:'), a.id);
  assert.equal(a.id.split(':').length, 5, a.id);
  // 同 uid 同 ms 的 chat 与 like 不撞（kind 在指纹里）
  assert.notEqual(normalize('like', { user: { id: '9', nickName: 'a' } }, ctx).id, a.id);
  // 没有 uid（DOM 轮询那条路）→ anon 占位，不能算出双冒号空段
  assert.ok(!normalize('enter', { user: { id: '', nickName: '路人' } }, ctx).id.includes('::'));
  // 不同内容/不同 ts → 不同 id
  assert.notEqual(normalize('chat', { ...raw, content: '哈喽' }, ctx).id, a.id);
  assert.notEqual(normalize('chat', raw, { ...ctx, ts: ctx.ts + 1 }).id, a.id);
  // 同 uid 同 ms 的两条 gift（无 msg_id）礼物不同 → 不撞
  const g1 = normalize('gift', { user: { id: '9', nickName: 'a' }, giftName: 'A', count: 1 }, ctx);
  const g2 = normalize('gift', { user: { id: '9', nickName: 'a' }, giftName: 'B', count: 1 }, ctx);
  assert.notEqual(g1.id, g2.id);
  void eventId; void fingerprint;
}

// 4. 五类 kind 都在（0.1.0 读弹幕体验不回退：评论/礼物/进场/点赞/关注）
{
  const kinds = [
    ['chat', { content: 'x' }], ['enter', {}], ['like', {}], ['follow', {}],
    ['gift', { giftName: 'g', diamondCount: 1 }],
  ].map(([k, raw]) => normalize(k, { user: { id: '1', nickName: 'n' }, ...raw }, ctx));
  assert.deepEqual(kinds.map(e => e.kind), ['chat', 'enter', 'like', 'follow', 'gift']);
  for (const e of kinds) {
    assert.ok(e.id && e.ts && e.platform === PLATFORM, e.kind);
    assert.ok(e.user && typeof e.user.uid === 'string');
  }
}

// 5. 昵称清洗：空 / 纯符号 → 观众；超长截断；零宽字符去掉
{
  assert.equal(cleanNick(''), '观众');
  assert.equal(cleanNick('***'), '观众');
  assert.equal(cleanNick('a\u200bb'), 'ab');
  assert.equal(cleanNick('x'.repeat(50)).length, 24);
  const e = normalize('chat', { user: { id: '1', nickName: '' }, content: 'x' }, ctx);
  assert.equal(e.user.name, '观众');
}

// 6. 风控信号：-352 / -412 / 验证码；普通弹幕不算
{
  for (const s of [-352, -412, '-352', '-412', '操作过于频繁，请稍后再试（-412）', '请输入验证码', 'captcha'])
    assert.ok(isRiskSignal(s), String(s));
  for (const s of ['WebcastChatMessage', '你好', 0, '', null, undefined, 200])
    assert.ok(!isRiskSignal(s), String(s));
  assert.ok(!isRiskSignal('验证'), '单个「验证」太宽（弹幕里都有），不当风控');
}

// 7. system 事件（风控停写那份）：text 是 source.offline，能过家校验
{
  const e = systemEvent('source.offline', ctx);
  assert.equal(e.kind, 'system');
  assert.equal(e.text, 'source.offline');
  assert.ok(e.id.startsWith('douyin:460957224524:system:'), e.id);
  assert.equal(e.user.name, 'system');
  assert.equal(typeof e.ts, 'number');
}

// 8. 去重窗口：见过 → true；有界（超过 limit 丢最老）
{
  const d = new DedupeWindow(3);
  assert.equal(d.dup('a'), false);
  assert.equal(d.dup('a'), true);
  d.dup('b'); d.dup('c');
  d.dup('d');                 // 撑爆 → 丢最老的 'a'
  assert.equal(d.seen.size, 3);
  assert.equal(d.dup('a'), false, '窗口有界，a 已出窗 → 视为未知（宁可多落一条，不可漏落）');
}

console.log('test_events.mjs OK');
