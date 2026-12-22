// 메시지 시스템 네 가지의 동작 규칙. 화면(view.js)과 분리되어 있습니다.
// 규칙은 lab.py로 실제 카프카 4.4, RabbitMQ 4.4, Redis 8.12에서 확인한 것만 넣었습니다.
// 시간은 보기 좋게 줄였습니다: 세션 만료 45초 → 5초, 브로커 장애 감지 약 10초 → 3.5초.
'use strict';

const STEPS = ['접수', '결제', '배송'];
const NET = 520, COPY = 420, SESSION = 5000, ELECT = 3500, NPART = 3;

// 실험에 쓴 파이썬 클라이언트(librdkafka)와 같은 방식: CRC32(키) % 파티션 수
function crc32(text) {
  let c = ~0;
  for (const b of new TextEncoder().encode(text)) {
    c ^= b;
    for (let i = 0; i < 8; i++) c = (c >>> 1) ^ (0xedb88320 & -(c & 1));
  }
  return ~c >>> 0;
}
const partitionOf = order => crc32('주문' + order) % NPART;

class Sim {
  constructor(kind, { consumers = 3, useKey = true } = {}) {
    this.kind = kind;
    this.t = 0;
    this.timers = [];
    this.flies = [];
    this.log = [];
    this.sent = 0;
    this.lost = 0;
    this.doneBy = new Map();      // 메시지 id → 결제팀이 처리한 횟수
    this.doneOrder = new Map();   // 주문 번호 → 끝난 단계 순서
    this.analytics = 0;
    this.useKey = useKey;
    this.rr = 0;
    this.members = [];
    this.brokers = [1, 2, 3].map(id => ({ id, up: true }));
    this.parts = [0, 1, 2].map(p => ({
      p, log: [], leader: p + 1, replicas: [0, 1, 2].map(i => (p + i) % 3 + 1),
      copied: { 1: 0, 2: 0, 3: 0 }, electing: false, waiting: [],
    }));
    this.committed = { pay: [0, 0, 0], ana: [0, 0, 0] };
    this.position = { pay: [0, 0, 0], ana: [0, 0, 0] };
    this.owner = { pay: [null, null, null], ana: [null, null, null] };
    this.queues = { pay: [] };    // RabbitMQ: 팀마다 큐 하나
    this.entries = [];            // Redis Streams: 지워지지 않는 기록
    this.cursor = { pay: 0, ana: 0 };
    this.pending = new Map();     // Redis Streams: 받았지만 완료 표시가 없는 메시지
    for (let i = 0; i < consumers; i++) this.join('pay', true);
    if (kind === 'kafka') this.rebalance('pay', true);
  }

  after(ms, fn) { this.timers.push({ at: this.t + ms, fn }); }
  fly(msg, from, to, ms, cls = '') { this.flies.push({ msg, from, to, t0: this.t, t1: this.t + ms, cls }); }
  say(text) { this.log.unshift({ t: this.t, text }); this.log.length = Math.min(this.log.length, 5); }

  step(dt) {
    const end = this.t + dt;
    for (;;) {
      let next = null;
      for (const x of this.timers) if (x.at <= end && (!next || x.at < next.at)) next = x;
      if (!next) break;
      this.timers.splice(this.timers.indexOf(next), 1);
      this.t = Math.max(this.t, next.at);
      next.fn();
      this.pump();
    }
    this.t = end;
    this.flies = this.flies.filter(f => f.t1 > this.t);
    this.pump();
  }

  name(m) { return `주문${m.order} ${STEPS[m.step]}`; }

  // ── 보내기 ──
  send(m) {
    this.sent++;
    if (this.kind === 'kafka') this.sendKafka(m);
    else if (this.kind === 'rabbit') {
      this.fly(m, 'prod', 'exchange', NET);
      this.after(NET, () => {
        for (const g of Object.keys(this.queues)) this.queues[g].push({ m, to: null, again: false });
        this.say(`${this.name(m)}: 익스체인지가 큐 ${Object.keys(this.queues).length}개에 넣었습니다`);
      });
    } else if (this.kind === 'stream') {
      this.fly(m, 'prod', 'stream', NET);
      this.after(NET, () => { this.entries.push(m); this.say(`${this.name(m)}: 스트림 끝에 추가했습니다`); });
    } else {
      this.fly(m, 'prod', 'channel', NET);
      this.after(NET, () => {
        const on = this.members.filter(c => c.alive);
        for (const c of on) { this.fly(m, 'channel', 'c:' + c.name, NET); this.after(NET, () => c.alive && c.inbox.push(m)); }
        if (!on.length) { this.lost++; this.say(`${this.name(m)}: 접속한 구독자가 없어 사라졌습니다`); }
        else this.say(`${this.name(m)}: 접속 중인 구독자 ${on.length}명 모두에게 보냈습니다`);
      });
    }
  }

  sendKafka(m) {
    const p = this.useKey ? partitionOf(m.order) : this.rr++ % NPART;
    this.deliver({ ...m, p }, this.parts[p]);
  }

  deliver(m, part) {
    if (!this.brokers[part.leader - 1].up || part.waiting.length) {
      this.hold(m, part);
      if (part.waiting.length === 1) this.say(`${this.name(m)}: 파티션 ${part.p}의 리더가 응답하지 않아 프로듀서가 기다립니다`);
    } else this.write(m, part);
  }

  hold(m, part) { part.waiting.push(m); part.waiting.sort((a, b) => a.id - b.id); }

  write(m, part) {
    const p = part.p;
    this.fly(m, 'prod', 'lane:' + p, NET);
    this.after(NET, () => {
      if (!this.brokers[part.leader - 1].up) { this.hold(m, part); return; }
      part.log.push(m);
      part.copied[part.leader] = part.log.length;
      this.say(`${this.name(m)}: 파티션 ${p}의 리더 kafka${part.leader}에 저장, 나머지 브로커로 복사합니다`);
      this.replicate(part);
    });
  }

  replicate(part) {
    const n = part.log.length, m = part.log[n - 1];
    for (const b of part.replicas) {
      if (b === part.leader || !this.brokers[b - 1].up) continue;
      this.fly(m, `rep:${part.p}:${part.leader}`, `rep:${part.p}:${b}`, COPY, 'copy');
      this.after(COPY, () => {
        if (this.brokers[b - 1].up && part.log[n - 1] === m) part.copied[b] = Math.max(part.copied[b], n);
      });
    }
  }

  // 살아 있는 복제본이 모두 받은 곳까지만 컨슈머가 읽을 수 있습니다
  readable(part) {
    return Math.min(...part.replicas.filter(b => this.brokers[b - 1].up).map(b => part.copied[b]), part.log.length);
  }

  // ── 브로커 ──
  killBroker(id) {
    const b = this.brokers[id - 1];
    if (!b.up || this.brokers.filter(x => x.up).length < 3) return;
    b.up = false;
    this.say(`kafka${id}가 멈췄습니다. 이 브로커가 리더인 파티션은 쓰기와 읽기가 멈춥니다`);
    for (const part of this.parts) {
      if (part.leader !== id) continue;
      part.electing = true;
      this.after(ELECT, () => {
        if (!part.electing) return;
        part.electing = false;
        part.leader = part.replicas.find(r => this.brokers[r - 1].up);
        // 새 리더가 아직 복사받지 못한 메시지는 저장 성공 응답(acks=all)도 못 받은 것이라 프로듀서가 다시 보냅니다
        part.waiting.unshift(...part.log.splice(part.copied[part.leader]));
        for (const r of part.replicas) part.copied[r] = Math.min(part.copied[r], part.log.length);
        this.say(`파티션 ${part.p}: 복사본을 갖고 있던 kafka${part.leader}가 새 리더가 됐습니다`);
        this.flush(part);
      });
    }
  }

  flush(part) {                   // 기다리던 메시지를 보낸 순서 그대로 다시 보냅니다
    if (!part.waiting.length || !this.brokers[part.leader - 1].up) return;
    this.write(part.waiting.shift(), part);
    this.after(140, () => this.flush(part));
  }

  reviveBroker(id) {
    const b = this.brokers[id - 1];
    if (b.up) return;
    b.up = true;
    for (const part of this.parts) {
      if (part.leader === id) { part.electing = false; this.flush(part); continue; }
      part.copied[id] = part.log.length;
    }
    this.say(`kafka${id}가 돌아와 밀린 메시지를 복사받고 복제본으로 참여합니다`);
  }

  // ── 컨슈머 ──
  join(group, quiet) {
    const same = this.members.filter(c => c.group === group && !c.gone);
    if (group === 'ana' && same.length) return;
    let n = 1;
    while (same.some(c => c.name === 'C' + n)) n++;
    const c = { name: group === 'ana' ? '분석팀' : 'C' + n, group, alive: true, busy: null, inbox: [], diedAt: 0 };
    this.members.push(c);
    this.members.sort((a, b) => (a.group === 'ana') - (b.group === 'ana') || a.name.localeCompare(b.name));
    if (group === 'ana' && this.kind === 'rabbit') this.queues.ana = [];
    if (quiet) return;
    if (this.kind === 'kafka') this.rebalance(group);
    else if (group === 'ana') this.say({
      rabbit: '분석팀 큐를 만들었습니다. 지금부터 오는 메시지만 들어옵니다',
      stream: '분석팀 그룹이 스트림을 처음부터 읽습니다',
      pubsub: '분석팀이 구독을 시작했습니다. 지나간 메시지는 받지 못합니다',
    }[this.kind]);
    else this.say(`${c.name}이 들어왔습니다`);
  }

  leave() {                       // 정상 종료: 마지막 컨슈머가 하던 일을 마치고 나감
    const c = this.members.filter(x => x.group === 'pay' && !x.gone).pop();
    if (!c) return;
    if (c.alive && c.busy) this.finish(c);
    this.remove(c);
    if (this.kind === 'kafka') this.rebalance('pay');
  }

  remove(c) { c.gone = true; c.alive = false; this.members = this.members.filter(x => x !== c); }

  kill(name) {
    const c = this.members.find(x => x.name === name);
    if (!c || !c.alive) return;
    c.alive = false;
    c.diedAt = this.t;
    const held = c.busy;
    c.busy = null;
    if (this.kind === 'kafka') {
      this.say(`${name}이 죽었습니다. 카프카는 하트비트가 끊긴 채 45초가 지나야 알아챕니다`);
      this.after(SESSION, () => {
        if (c.gone) return;
        this.remove(c);
        this.rebalance(c.group);
      });
    } else if (this.kind === 'rabbit') {
      if (held) { held.item.to = null; held.item.again = true; }
      this.say(held ? `${name}의 연결이 끊기자 ${this.name(held.m)}을 바로 큐로 되돌렸습니다` : `${name}의 연결이 끊겼습니다`);
      this.after(1200, () => this.remove(c));
    } else if (this.kind === 'stream') {
      this.say(held ? `${name}이 죽었습니다. ${this.name(held.m)}은 대기 목록에 남아 있습니다` : `${name}이 죽었습니다`);
      this.after(1200, () => this.remove(c));
    } else {
      this.lost += (held ? 1 : 0) + c.inbox.length;
      this.say(`${name}이 죽었습니다. 처리하던 메시지는 다시 받을 수 없습니다`);
      this.after(1200, () => this.remove(c));
    }
  }

  claim() {                       // Redis Streams: XAUTOCLAIM
    const ids = [...this.pending.values()].filter(x => !x.by.alive);
    ids.forEach(x => { x.claimable = true; });
    if (ids.length) this.say(`XAUTOCLAIM으로 대기 목록의 ${ids.length}개를 살아 있는 컨슈머에게 넘깁니다`);
  }
  stuck() { return [...this.pending.values()].filter(x => !x.by.alive && !x.claimable).length; }

  rebalance(group, quiet) {
    const on = this.members.filter(c => c.group === group && !c.gone);
    const own = this.owner[group], old = [...own];
    if (!on.length) { own.fill(null); return; }
    const max = Math.ceil(NPART / on.length), min = Math.floor(NPART / on.length);
    const count = new Map(on.map(c => [c, 0]));
    let extra = NPART % on.length;
    own.forEach((c, p) => {        // 원래 맡던 파티션은 되도록 유지
      const n = count.get(c);
      if (n === undefined || n >= max || (n >= min && extra <= 0)) { own[p] = null; return; }
      if (n >= min) extra--;
      count.set(c, n + 1);
    });
    own.forEach((c, p) => {
      if (c) return;
      const pick = [...count].sort((a, b) => a[1] - b[1])[0][0];
      own[p] = pick; count.set(pick, count.get(pick) + 1);
    });
    own.forEach((c, p) => {
      if (c === old[p]) return;
      if (old[p]?.busy?.p === p) old[p].busy = null;
      this.position[group][p] = this.committed[group][p];
    });
    if (!quiet) this.say(`리밸런싱: ${own.map((c, p) => `파티션${p}→${c.name}`).join(', ')}`);
  }

  // ── 일 나눠 주기 ──
  pump() {
    for (const c of this.members) {
      if (!c.alive) continue;
      if (c.busy) { if (this.t >= c.busy.until) this.finish(c); else continue; }
      const job = this.take(c);
      if (!job) continue;
      if (job.from) this.fly(job.m, job.from, 'c:' + c.name, NET);
      const speed = c.group === 'ana' ? 0.35 : 1;
      c.busy = { ...job, from: this.t + (job.from ? NET : 0), until: this.t + (job.from ? NET : 0) + job.m.ms * speed };
    }
  }

  take(c) {
    const g = c.group;
    if (this.kind === 'kafka') {
      let best = null;
      for (const part of this.parts) {
        const p = part.p, o = this.position[g][p];
        if (this.owner[g][p] !== c || part.electing || !this.brokers[part.leader - 1].up || o >= this.readable(part)) continue;
        if (!best || part.log[o].id < best.m.id) best = { m: part.log[o], p, o, from: `cell:${p}:${o}` };
      }
      if (best) this.position[g][best.p]++;
      return best;
    }
    if (this.kind === 'rabbit') {
      const item = this.queues[g]?.find(x => !x.to);
      if (!item) return null;
      item.to = c;
      return { m: item.m, item, from: `q:${g}:${item.m.id}` };
    }
    if (this.kind === 'stream') {
      const mine = [...this.pending.values()].find(x => x.g === g && x.claimable);
      if (mine) { mine.by = c; mine.claimable = false; return { m: mine.m, pend: mine, from: `e:${mine.m.id}` }; }
      const m = this.entries[this.cursor[g]];
      if (!m) return null;
      this.cursor[g]++;
      const pend = { m, by: c, g };
      this.pending.set(g + m.id, pend);
      return { m, pend, from: `e:${m.id}` };
    }
    const m = c.inbox.shift();
    return m ? { m } : null;
  }

  finish(c) {
    const { m, p, o, item } = c.busy;
    c.busy = null;
    c.flash = this.t;
    if (this.kind === 'kafka') this.committed[c.group][p] = o + 1;
    if (this.kind === 'rabbit') this.queues[c.group] = this.queues[c.group].filter(x => x !== item);
    if (this.kind === 'stream') this.pending.delete(c.group + m.id);
    if (c.group === 'ana') { this.analytics++; return; }
    this.doneBy.set(m.id, (this.doneBy.get(m.id) || 0) + 1);
    if (this.kind === 'pubsub' && this.doneBy.get(m.id) > 1) return;
    if (!this.doneOrder.has(m.order)) this.doneOrder.set(m.order, []);
    this.doneOrder.get(m.order).push(m.step);
  }

  stats() {
    let broken = 0;
    for (const s of this.doneOrder.values()) if (s.some((x, i) => i && x < s[i - 1])) broken++;
    const runs = [...this.doneBy.values()].reduce((a, b) => a + b, 0);
    return { sent: this.sent, done: this.doneBy.size, runs, broken, analytics: this.analytics, lost: this.lost };
  }
}

if (typeof module !== 'undefined') module.exports = { Sim, partitionOf, crc32 };
