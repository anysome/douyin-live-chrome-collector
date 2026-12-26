// 抖音采集器 · 批量上报（A6）
// =============================================================================
// 攒一批一次性 POST 到 /funlive/home/events，失败的放回缓冲下轮重试（保序、不丢）。
// **只走 /funlive/home/events 一条写入路径**（HOME-API §4），不降级旧 /funlive/api/ingest。
//
// 幂等靠 event.id（家按 id 去重，重复计入 dups）：所以「断网重试」不会产生重复事件。
// 风控命中（stopWrite）后自己停写 —— 这之后的平台事件不再进缓冲，只放行 system 事件。
// =============================================================================

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

export class Poster {
  /**
   * @param {object} o
   * @param {string} o.home     家的地址（控制端口，如 http://127.0.0.1:7390）
   * @param {string} o.session  场次 id（空串 = 不传，家按当前场次补）
   * @param {number} [o.batch]   攒够多少条发一次（默认 20）
   * @param {number} [o.flushMs] 最长攒多久（默认 100ms，架构 §3.2 说的那个数）
   */
  constructor({ home, session = '', batch = 20, flushMs = 100, timeoutMs = 5000, maxRetry = 5 }) {
    this.base = String(home || '').replace(/\/+$/, '');
    this.session = session;
    this.batch = Math.max(1, batch | 0);
    this.flushMs = Math.max(10, flushMs | 0);
    this.timeoutMs = timeoutMs;
    this.maxRetry = maxRetry;
    this.buf = [];          // 待发
    this.retry = [];        // 上轮失败、等着重发的（保序放回 buf 前面）
    this.timer = null;
    this.inflight = false;
    this.stopped = false;   // 风控停写
    this.accepted = 0;
    this.dups = 0;
    this.rejected = 0;
    this.failed = 0;        // 失败批次次数
    this.rounds = 0;        // 已发出的批次次数
    this.onRejected = null; // (index, reason) => void
  }

  /** 加一条事件。风控停写后只放行 system（source.offline 必须能落地）。 */
  add(evt) {
    if (this.stopped && evt.kind !== 'system') return false;
    this.buf.push(evt);
    // 攒满 batch 或 到 flushMs 窗口：都走定时器（不在 add 里硬 await，
    // 攒批窗口到点 / 攒满都是「下一次 flush」，不在消息回调里阻塞）
    if (!this.timer) {
      this.timer = setTimeout(() => { this.timer = null; this.flush(); }, this.buf.length >= this.batch ? 0 : this.flushMs);
      if (this.timer.unref) this.timer.unref();
    }
    return true;
  }

  /** 丢掉攒着还没发的事件（风控停写时用：平台事件不该再上报）。 */
  dropPending() {
    const n = this.buf.length;
    this.buf = [];
    if (this.timer) { clearTimeout(this.timer); this.timer = null; }
    return n;
  }

  /**
   * 停止平台事件上报（风控命中）。之后 add 只收 system。
   *
   * 停写口径（docs/COLLECTOR-DOUYIN.md「风控停写」）：
   *   buf（攒着没发）  → 丢弃
   *   在途那批（POST 已发出）→ 算已落地，不撤
   *   retry（失败等重传）  → **丢弃**（不丢就会被退避定时器 / kick 补发出去，判据 A 破）
   * 返回「停写这一刻丢了多少条」= buf + retry 的总数（在途那批不算）。
   */
  stopWrite() {
    this.stopped = true;
    const n = this.buf.length + this.retry.length;
    this.buf = [];
    this.retry = [];
    if (this.timer) { clearTimeout(this.timer); this.timer = null; }
    return n;
  }

  /**
   * 立刻发一次。停写后只放行 system 那一条 —— retry 里残留的平台事件不能被「顺手带走」。
   * @param {boolean} [systemOnly] 只发 system（停写后的 kick 走这条）
   */
  kick(systemOnly = this.stopped) {
    if (this.timer) { clearTimeout(this.timer); this.timer = null; }
    if (!systemOnly) return this.flush();
    // 只把 buf 里的 system 挑出来发，发完从 buf 里摘掉（不连同 retry 一起带出去）
    const sys = this.buf.filter((e) => e && e.kind === 'system');
    if (!sys.length) return Promise.resolve();
    this.buf = this.buf.filter((e) => !(e && e.kind === 'system'));
    return this.postBatch(sys);
  }

  /** 直接 POST 一批（不进 buf/retry 状态机，kick 的 systemOnly 分支用）。 */
  async postBatch(items) {
    if (this.inflight) return;
    this.inflight = true;
    try {
      const ok = await this.post(items);
      if (ok) this.rounds++;
    } finally {
      this.inflight = false;
    }
  }

  /** 待发 + 等重试的条数（控制台/收尾统计用）。 */
  pending() {
    return this.buf.length + this.retry.length;
  }

  /** 把 buffer 发出去；失败整批回到 retry 等下一轮重发。 */
  async flush() {
    if (this.inflight) return;
    if (!this.buf.length && !this.retry.length) return;
    // 停写后平台事件不再出网 —— 只放行 system 批（source.offline 必须能落地）
    const isSystemBatch = this.buf.length > 0 && this.buf.every((e) => e && e.kind === 'system')
      && this.retry.length === 0;
    if (this.stopped && !isSystemBatch) return;
    this.inflight = true;
    try {
      if (this.retry.length) this.buf = this.retry.concat(this.buf);
      this.retry = [];
      while (this.buf.length) {
        const items = this.buf.splice(0, Math.max(this.batch, 1));
        const ok = await this.post(items);
        if (!ok) {
          // 失败：整批放回最前面（保序），下次重试 —— 靠 event.id 幂等，重发不会重复
          this.retry = items.concat(this.retry);
          this.failed++;
          break;
        }
        this.rounds++;
      }
      if (this.retry.length) this.scheduleRetry();
    } finally {
      this.inflight = false;
    }
  }

  scheduleRetry() {
    if (this.timer) return;
    if (this.failed > this.maxRetry * 1000) return;   // 兜底：别无限空转
    const backoff = Math.min(1000 * (2 ** Math.min(this.failed, 6)), 15000);
    this.timer = setTimeout(() => { this.timer = null; this.flush(); }, backoff);
    if (this.timer.unref) this.timer.unref();
  }

  /** 收尾：把攒着的都吐出去（最多再试 maxRetry 轮）。失败重试中的 setTimeout 不管，直接拉一轮。 */
  async close() {
    for (let i = 0; i <= this.maxRetry; i++) {
      await this.flush();
      if (!this.pending()) return;
      await sleep(Math.min(300 * (i + 1), 2000));
    }
  }

  async post(items) {
    const body = { events: items };
    if (this.session) body.session = this.session;
    const ac = new AbortController();
    const t = setTimeout(() => ac.abort(), this.timeoutMs);
    try {
      const r = await fetch(`${this.base}/funlive/home/events`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
        signal: ac.signal,
      });
      if (!r.ok) {
        const txt = await r.text().catch(() => '');
        throw new Error(`HTTP ${r.status} ${String(txt).slice(0, 200)}`);
      }
      const d = await r.json().catch(() => ({}));
      this.accepted += Number(d.accepted || 0);
      this.dups += Number(d.dups || 0);
      const rej = d.rejected || [];
      this.rejected += rej.length;
      for (const x of rej.slice(0, 3)) {
        console.warn(`[douyin] 家拒收 #${x.index}: ${x.reason}`);
        if (this.onRejected) this.onRejected(x.index, x.reason);
      }
      return true;
    } catch (e) {
      console.warn(`[douyin] 上报失败 ${e.message}，${items.length} 条下一轮重试`);
      return false;
    } finally {
      clearTimeout(t);
    }
  }

  stats() {
    return {
      accepted: this.accepted,
      dups: this.dups,
      rejected: this.rejected,
      failed: this.failed,
      rounds: this.rounds,
      pending: this.pending(),
      stopped: this.stopped,
    };
  }
}
