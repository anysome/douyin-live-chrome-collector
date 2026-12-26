#!/usr/bin/env node
// 抖音采集器 · 上报层自测：node --test tests/test_poster.mjs
// 起一个最小的假「家」HTTP 服务（/funlive/home/events），验证：
//   ① 批量上报（攒批 / flush-ms）
//   ② 失败重试不产生重复（家侧 dups 能体现）
//   ③ 风控停写后只放行 system
import assert from 'node:assert/strict';
import http from 'node:http';
import { Poster } from '../poster.mjs';
import { normalize, systemEvent } from '../events.mjs';

const receive = [];        // 每一次 POST 收到的 events
let failNext = 0;          // 接下来几次 POST 返回 500
let dupsSeen = 0;
const seenIds = new Set();
let seqCur = 100000;             // 家侧 seq 游标（与 home/events.py:253 同语义：写入时才分配、单调递增）
const arrival = [];              // 家侧到货的 id 顺序（T2 判据 C：保序就在这里看）

const server = http.createServer((req, res) => {
  let raw = '';
  req.on('data', (c) => { raw += c; });
  req.on('end', () => {
    if (req.method === 'POST' && req.url === '/funlive/home/events') {
      if (failNext > 0) {
        failNext--;
        res.writeHead(500, { 'Content-Type': 'application/json' });
        res.end('{"ok":false,"error":"boom"}');
        return;
      }
      const body = JSON.parse(raw || '{}');
      const events = body.events || [];
      let dups = 0, accepted = 0;
      for (const e of events) {
        if (seenIds.has(e.id)) { dups++; dupsSeen++; arrival.push(`${e.id}(dup)`); continue; }
        seenIds.add(e.id); accepted++;
        e.seq = ++seqCur;          // ← seq 是家侧按**到货顺序**分配的，不是采集器带的
        arrival.push(e.id);
      }
      receive.push({ session: body.session, events });
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ ok: true, accepted, dups, seq: seqCur }));
      return;
    }
    res.writeHead(404); res.end('nope');
  });
});
await new Promise((r) => server.listen(0, '127.0.0.1', r));
const base = `http://127.0.0.1:${server.address().port}`;

const ctx = { room: '460957224524', ts: 1742000000123 };
const mk = (i) => normalize('chat', { user: { id: String(i), nickName: `u${i}` }, content: `m${i}` },
  { ...ctx, ts: ctx.ts + i, msgId: `m-${i}` });

// ---- ① 批量：20 条 / flush 100ms，攒够一次发出去 ----
{
  const p = new Poster({ home: base, session: 's1', batch: 20, flushMs: 50 });
  for (let i = 0; i < 20; i++) p.add(mk(i));
  await p.flush();
  assert.equal(receive.length, 1, '一次 POST 带 20 条（批量）');
  assert.equal(receive[0].events.length, 20);
  assert.equal(receive[0].session, 's1', 'session 在请求体里（缺省由家按当前场次补）');
  assert.equal(p.accepted, 20);
  assert.equal(p.pending(), 0);
}

// ---- ② 失败重试：同一批重发 → 家按 id 去重，不产生重复事件 ----
{
  failNext = 1;
  const p = new Poster({ home: base, session: 's1', batch: 5, flushMs: 50 });
  const evs = [21, 22, 23].map(mk);
  for (const e of evs) p.add(e);
  await p.flush();                      // 第一次 500 → 整批回到 retry
  assert.equal(p.failed, 1);
  assert.equal(p.pending(), 3, '失败整批保序放回缓冲');
  await p.flush();                      // 第二次成功
  assert.equal(p.pending(), 0);
  assert.equal(p.failed, 1);
  // 断网重试这件事对消费者透明：这三条只落地一次
  assert.equal(p.accepted, 3, '三条都收到了（只落一次）');
  assert.equal(p.dups, 0);
  assert.equal(dupsSeen, 0);
  // 同一批**再发一次**（模拟「家其实收了、只是响应丢了」）→ 全靠 event.id 幂等
  const p2 = new Poster({ home: base, session: 's1', batch: 5, flushMs: 50 });
  for (const e of evs) p2.add(e);
  await p2.flush();
  assert.equal(p2.accepted, 0, '重复 id 不入库');
  assert.equal(p2.dups, 3, '家侧 dups=3 —— 幂等靠 event.id');
  assert.equal(seenIds.size, 23, '没有重复落盘（20 + 3）');
}

// ---- ③ 风控停写：平台事件不再上报，只放行 system ----
{
  const p = new Poster({ home: base, session: 's1', batch: 100, flushMs: 5000 });
  p.add(mk(30)); p.add(mk(31));
  assert.equal(p.stopWrite(), 2, '攒着还没发的平台事件被丢掉');
  assert.equal(p.add(mk(32)), false, '停写后平台事件不再进缓冲');
  assert.equal(p.add(systemEvent('source.offline', ctx)), true, 'system 事件放行');
  await p.flush();
  const last = receive[receive.length - 1].events;
  assert.equal(last.length, 1);
  assert.equal(last[0].kind, 'system');
  assert.equal(last[0].text, 'source.offline');
  assert.equal(p.stopped, true);
}

// ---- ③b 停写压 retry 路径：失败 → retry 非空 → stopWrite → kick → 家侧只收到 system ----
// 这条是 T1 判据 A/D 的前提：风控命中那一刻正好也是网络最容易失败的时刻，
// retry 里的平台事件在停写之后一条都不能被退避定时器 / kick 补发出去。
// 三处约束逐条压：① stopWrite 清 retry + clearTimeout  ② flush 的 stopped 守卫  ③ kick 只放 system
{
  failNext = 1;
  const p = new Poster({ home: base, session: 's1', batch: 5, flushMs: 5000 });  // 攒批窗口拉长，buf 里能压住
  p.add(mk(50)); p.add(mk(51));
  await p.flush();                      // 第一次 500 → 两条回到 retry
  assert.equal(p.failed, 1);
  assert.equal(p.retry.length, 2, '失败批在 retry 里等着重传');
  p.add(mk(52));                        // 攒批窗口 5s，这条还压在 buf 里
  const before = receive.length;
  const dropped = p.stopWrite();        // 停写：buf + retry 一起丢
  assert.equal(dropped, 3, '丢弃数 = buf(1) + retry(2)（在途那批不算）');
  assert.equal(p.retry.length, 0, 'stopWrite 清 retry');
  assert.equal(p.buf.length, 0, 'stopWrite 清 buf');
  assert.equal(p.add(mk(53)), false, '停写后平台事件不再进缓冲');
  assert.equal(p.add(systemEvent('source.offline', ctx)), true, 'system 仍放行');
  await p.kick();                       // 停写后的 kick 只放 system 那一条
  const got = receive.slice(before).flatMap((x) => x.events.map((e) => e.kind));
  assert.deepEqual(got, ['system'], '家侧收到的只有 system，retry 里那两条一条都没出去');
  // 退避定时器已被 clearTimeout：再等一段（> 2s 那次退避）也不会有补发的批次
  await new Promise((r) => setTimeout(r, 400));
  assert.equal(receive.length, before + 1, '退避定时器已取消，没有补发的批次');
  assert.equal(seenIds.has('m-50'), false, 'retry 里的平台事件没落地（判据 A）');
  assert.equal(seenIds.has('m-51'), false);
  assert.equal(seenIds.has('m-52'), false);
  // 停写后 flush 也不能把平台事件放出去（守卫：stopped && !isSystemBatch → return，判据 D）
  await p.flush();
  assert.equal(receive.length, before + 1, '停写后 flush 不出平台事件');
  // 但 system 批照样走 flush（isSystemBatch 分支不能把 system 也拦死）
  p.add(systemEvent('source.offline', ctx));
  await p.flush();
  assert.equal(receive.length, before + 2, 'system 批照样能落地（停写不拦 system）');
  assert.equal(receive[receive.length - 1].events[0].kind, 'system');
}

// ---- ⑤ 整批保序（T2 判据 C）：失败重试之后，到货顺序 / seq 仍与采集器产生顺序一致 ----
// 保序靠的是**数组顺序**（不是排序，也不是 seq 自己会回退）：
//   ① 失败回填 `retry = items.concat(this.retry)`（失败批回队头）
//   ② 下轮开头 `buf = this.retry.concat(this.buf)`（retry 拼在最新攒的前面）
//   ③ `while` 逐批 await，失败就 `break`，后面的批次留在 buf 里等下一轮
//
// ⚠️ 这条用例钉得住什么、钉不住什么（三种改法都实跑过，别读成「改反就红」）：
//   只翻 ① `items.concat(this.retry)` → `this.retry.concat(items)`       → 绿（钉不住）
//   只翻 ② `this.retry.concat(this.buf)` → `this.buf.concat(this.retry)` → 红 actual=[102,103,100,101]
//   ① ② 两处一起翻                                                       → 红 actual=[102,103,100,101]
// 只翻 ① 时失败批落回队尾，但下一轮 ② 又把它搬回最前面 —— 结果一样、用例照样绿。
// 保序靠的是 ① 和 ② 的左右咬合：改一处必须回头看另一处。
// ⚠️ 前提：这 4 条 id 互不相同。家侧 dup 不分配 seq（home/events.py 的 `dups += 1; continue`），
// 所以 `seqs.length === 4` / 「seq 严格递增」只在全批无 dup 时成立 —— 往这里塞一条重复 id 先挂的是这条。
{
  failNext = 1;                                    // 只让第一批失败
  const p = new Poster({ home: base, session: 's1', batch: 2, flushMs: 5000 });
  const start = arrival.length;
  p.add(mk(100)); p.add(mk(101)); p.add(mk(102)); p.add(mk(103));
  await p.flush();                                 // 第 1 批 [100,101] 500 → retry；buf 剩 [102,103]
  assert.equal(p.failed, 1, '第 1 批失败');
  assert.deepEqual(p.retry.map((e) => e.id), ['douyin:m-100', 'douyin:m-101'], '失败批在 retry 里');
  assert.deepEqual(p.buf.map((e) => e.id), ['douyin:m-102', 'douyin:m-103'],
    '失败 break 之后后面的批次还留在 buf 里，没有先跑出去（③）');
  await p.flush();                                 // retry 拼在 buf 前面 → 两批都成功
  assert.equal(p.pending(), 0, '全部发完');
  assert.deepEqual(arrival.slice(start),
    ['douyin:m-100', 'douyin:m-101', 'douyin:m-102', 'douyin:m-103'],
    '家侧到货顺序 = 采集器产生顺序（保序，不因失败重试被拍乱）');
  const seqs = receive.slice(-2).flatMap((x) => x.events.map((e) => e.seq));
  assert.equal(seqs.length, 4);
  assert.deepEqual([...seqs].sort((a, b) => a - b), seqs, 'seq 严格递增（家侧写入时按到货顺序分配）');
}

// ---- ④ 家不在：失败不崩、不丢（retry 里留着）----
{
  const p = new Poster({ home: 'http://127.0.0.1:1', session: 's1', batch: 2, flushMs: 50, timeoutMs: 500 });
  p.add(mk(40));
  await p.flush();
  assert.equal(p.failed, 1);
  assert.equal(p.pending(), 1);
}

server.close();
console.log('test_poster.mjs OK');
