// sim.js의 상태를 SVG로 그립니다. 넓은 화면에서는 왼쪽에서 오른쪽으로, 좁은 화면에서는 위에서 아래로 흐릅니다.
'use strict';

const HUES = ['#3f6df6', '#ee5f36', '#0e9b76', '#9355ea', '#dd3f7e', '#0c8bb8', '#b97700'];
const color = order => HUES[(order - 1) % HUES.length];
const TITLES = {
  kafka: ['카프카', '파티션에 이어 적고, 읽은 위치를 기억'],
  rabbit: ['RabbitMQ', '큐에서 꺼내 주고, 끝나면 삭제'],
  stream: ['Redis Streams', '기록은 남기고, 완료 표시로 관리'],
  pubsub: ['Redis Pub/Sub', '접속한 사람에게 바로 전달, 저장 없음'],
};
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const n1 = v => (+v).toFixed(1);
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const mix = (a, b, k) => ({ x: a.x + (b.x - a.x) * k, y: a.y + (b.y - a.y) * k });

class Stage {
  constructor(svg, sim) { this.svg = svg; this.reset(sim); }
  reset(sim) { this.sim = sim; this.smooth = new Map(); this.seen = new Map(); }

  // 값이 갑자기 튀지 않고 목표까지 따라가게 합니다
  ease(key, to) {
    const now = this.smooth.has(key) ? this.smooth.get(key) : to;
    const v = Math.abs(to - now) < 0.4 ? to : now + (to - now) * 0.26;
    this.smooth.set(key, v);
    return v;
  }

  draw() {
    const W = this.svg.clientWidth || 340, wide = W >= 760;
    this.at = {};                 // 이름 → 자리. via는 곡선과 만나는 끝점입니다
    this.under = []; this.out = [];
    const g = this.g = wide ? this.wide(W) : this.tall(W);
    this.producer(g);
    this[this.sim.kind](g);
    this.consumers(g);
    this.flying();
    if (this.h !== g.H || this.w !== W) {
      this.svg.setAttribute('viewBox', `0 0 ${W} ${g.H}`);
      this.svg.style.height = g.H + 'px';
      this.h = g.H; this.w = W;
    }
    this.svg.innerHTML = this.under.join('') + this.out.join('');
  }

  wide(W) {
    const n = this.sim.members.length, cw = 190, lanes = this.sim.kind === 'kafka' && n <= 3;
    const pitch = n <= 3 ? 126 : Math.min(74, 440 / n), h = Math.min(58, pitch - 8), x = 262, w = W - x - cw - 150;
    return {
      wide: true, W, H: 478, x, w, pitch: 62, tile: 56, band: 36,
      cons: i => ({ x: W - cw - 1, y: lanes ? 97 + i * 130 : 252 + (i - (n - 1) / 2) * pitch - h / 2, w: cw, h }),
    };
  }
  tall(W) {
    const cw = (W - 26) / 3, rows = Math.max(2, Math.ceil(this.sim.members.length / 3));
    return {
      wide: false, W, H: 432 + rows * 66, x: 1, w: W - 2, col: cw, pitch: 31, tile: 27, band: cw - 34,
      cons: i => ({ x: 1 + (i % 3) * (cw + 12), y: 430 + Math.floor(i / 3) * 66, w: cw, h: 58 }),
    };
  }

  put(s) { this.out.push(s); }
  rect(x, y, w, h, attr) { this.put(`<rect x="${n1(x)}" y="${n1(y)}" width="${n1(Math.max(0, w))}" height="${n1(Math.max(0, h))}" ${attr}/>`); }
  text(x, y, s, cls = '', attr = '') { this.put(`<text x="${n1(x)}" y="${n1(y)}" class="${cls}" ${attr}>${esc(s)}</text>`); }
  cell(x, y, w, h, m, { op = 1, dash = false, ring = '', done = false, lift = false } = {}) {
    const c = color(m.order), soft = dash || done;
    this.put(`<g opacity="${op}"${lift ? ' class="lift"' : ''}><rect x="${n1(x)}" y="${n1(y)}" width="${n1(w)}" height="${n1(h)}" rx="6" fill="${dash ? '#fff' : c}" fill-opacity="${done ? 0.13 : 1}" ${dash || ring ? `stroke="${ring || c}" stroke-width="${ring ? 2.5 : 1.4}"` : ''} ${dash ? 'stroke-dasharray="4 3"' : ''}/>`
      + `<text x="${n1(x + w / 2)}" y="${n1(y + h / 2 + 4.8)}" class="id" style="fill:${soft ? c : '#fff'}">${m.order} ${STEPS[m.step]}</text></g>`);
  }
  more(cx, cy, n) { this.rect(cx - 19, cy - 12, 38, 24, 'rx="12" fill="#fff" stroke="#d5d9e2"'); this.text(cx, cy + 5, '+' + n, 'tiny mid ink'); }

  // 두 점을 잇는 부드러운 띠. 메시지도 같은 곡선을 따라갑니다
  curve(a, b) {
    const [p, q] = this.g.wide ? [{ x: (a.x + b.x) / 2, y: a.y }, { x: (a.x + b.x) / 2, y: b.y }] : [{ x: a.x, y: (a.y + b.y) / 2 }, { x: b.x, y: (a.y + b.y) / 2 }];
    return { d: `M${n1(a.x)} ${n1(a.y)}C${n1(p.x)} ${n1(p.y)} ${n1(q.x)} ${n1(q.y)} ${n1(b.x)} ${n1(b.y)}`, on: k => mix(mix(mix(a, p, k), mix(p, q, k), k), mix(mix(p, q, k), mix(q, b, k), k), k) };
  }
  ribbon(a, b, { hue = '', width = 22, cls = 'ribbon' } = {}) {
    this.under.push(`<path d="${this.curve(a, b).d}" class="${cls}" style="stroke-width:${width}${hue ? `;stroke:${hue};opacity:.26` : ''}"/>`);
  }
  // 지금 from에서 to로 가는 메시지의 색
  hue(from, to) { const f = this.sim.flies.find(f => f.from.startsWith(from) && f.to.startsWith(to) && f.cls !== 'copy'); return f ? color(f.msg.order) : ''; }

  producer(g) {
    if (g.wide) {
      this.text(84, 246, '주문 서버', 'b end'); this.text(84, 267, '프로듀서', 'sub end');
      this.rect(98, 172, 8, 160, 'rx="4" class="bar1"');
      this.at.prod = { x: 106, y: 252 };
    } else {
      this.text(g.W / 2, 62, '주문 서버', 'b mid');
      this.rect(g.W / 2 - 60, 74, 120, 7, 'rx="3.5" class="bar1"');
      this.at.prod = { x: g.W / 2, y: 81 };
    }
  }

  // ── 카프카: 파티션 3개 × 복제본 3개 ──
  // u는 기록이 쌓이는 방향, v는 그 옆 방향입니다. 넓으면 u가 가로, 좁으면 세로가 됩니다
  kafka(g) {
    const s = this.sim, bw = g.wide ? Math.min(170, (g.w - 20) / 3) : g.col;
    s.brokers.forEach((b, i) => {
      const bx = g.x + i * (bw + (g.wide ? 10 : 12)), leads = s.parts.filter(p => p.leader === b.id && !p.electing).map(p => 'P' + p.p).join(' ');
      this.put(`<g class="hit" data-act="${b.up ? 'broker-kill' : 'broker-up'}" data-id="${b.id}">`);
      this.rect(bx, 2, bw, 34, `rx="17" class="${b.up ? 'pill' : 'dead'}"`);
      this.put(`<circle cx="${n1(bx + 15)}" cy="19" r="4" fill="${b.up ? '#0e9b76' : '#d93636'}"/>`);
      this.text(bx + 25, 24, 'kafka' + b.id, 'name ' + (b.up ? '' : 'red'));
      if (g.wide || !b.up) this.text(bx + bw - 13, 24, b.up ? (leads ? '리더 ' + leads : '복제본') : '멈춤', 'tiny end ' + (b.up ? '' : 'red'));
      this.put('</g>');
    });
    const ana = s.members.some(c => c.group === 'ana'), L = g.wide ? g.w : 6 * g.pitch + 4, V = g.band, thin = g.wide ? 9 : 7;
    s.parts.forEach((part, k) => {
      const X = g.wide ? g.x : g.x + k * (g.col + 12), Y = g.wide ? 108 + k * 130 : 164;
      const P = (u, v) => g.wide ? { x: X + u, y: Y + v } : { x: X + v, y: Y + u };
      const R = (u, v, lu, lv, attr) => { const p = P(u, v); this.rect(p.x, p.y, g.wide ? lu : lv, g.wide ? lv : lu, attr); };
      const n = Math.floor((L - 4) / g.pitch), up = s.brokers[part.leader - 1].up, pay = s.committed.pay[k];
      const low = ana ? Math.min(pay, s.committed.ana[k]) : pay;
      const start = this.ease('v' + k, clamp(low - 2, 0, Math.max(0, part.log.length - n)));
      const hidden = part.log.length - Math.floor(start) - n, end = L - (hidden > 0 ? (g.wide ? 46 : 28) : 0);
      const pu = o => 3 + (o - start) * g.pitch, vis = o => pu(o) > -2 && pu(o) + g.tile <= end + 1;
      const inlet = P(0, V / 2), outlet = P(L, V / 2);

      // 막대에서 나란히 출발해 파티션마다 갈라집니다
      const from = this.at['prod>lane:' + k] = { x: this.at.prod.x + (g.wide ? 0 : (k - 1) * 40), y: this.at.prod.y + (g.wide ? (k - 1) * 54 : 0) };
      this.ribbon(from, inlet, { hue: this.hue('prod', 'lane:' + k) });
      R(0, -3, L, V + 6, `rx="9" class="${up ? 'lane' : 'dead'}"`);
      if (g.wide) { this.text(X, Y - 14, '파티션 ' + k, 'b halo'); this.text(X + 66, Y - 14, part.electing ? '리더 없음' : '리더 kafka' + part.leader, 'sub halo ' + (up ? '' : 'red')); }
      else { this.text(X, Y - 29, '파티션 ' + k, 'b halo'); this.text(X, Y - 11, part.electing ? '리더 없음' : 'kafka' + part.leader, 'sub halo ' + (up ? '' : 'red')); }

      const readable = s.readable(part);
      part.log.forEach((m, o) => {
        const p = P(clamp(pu(o), 0, L - g.tile), 0), c = P(clamp(pu(o), 0, L - g.tile) + g.tile / 2, V / 2);
        this.at[`cell:${k}:${o}`] = { ...c, via: outlet };
        if (vis(o)) this.cell(p.x, p.y, g.wide ? g.tile : V, g.wide ? V : g.tile, m, { dash: o >= readable, done: o < pay, op: up ? 1 : 0.35 });
      });
      this.at['lane:' + k] = { ...P(clamp(pu(part.log.length), 0, L - g.tile) + g.tile / 2, V / 2), via: inlet };
      const last = clamp(pu(part.log.length - 1), 0, L - g.tile) + g.tile / 2;
      this.at[`rep:${k}:${part.leader}`] = P(last, V / 2);
      if (hidden > 0) { const p = P(L - (g.wide ? 23 : 13), V / 2); this.more(p.x, p.y, hidden + 1); }

      part.replicas.filter(b => b !== part.leader).forEach((b, i) => {
        const v = V + 11 + i * (thin + 5), on = s.brokers[b - 1].up;
        R(0, v, L, thin, `rx="${thin / 2}" class="${on ? 'copy' : 'dead'}"`);
        part.log.slice(0, part.copied[b]).forEach((m, o) => vis(o) && R(pu(o), v, g.tile, thin, `rx="${thin / 2}" fill="${color(m.order)}" opacity="${on ? 0.55 : 0.15}"`));
        if (g.wide) this.text(X - 8, Y + v + thin, 'kafka' + b, 'tiny end halo ' + (on ? '' : 'red'));
        else this.text(X + v + thin / 2, Y - 6, b, 'tiny mid halo ' + (on ? '' : 'red'));
        this.at[`rep:${k}:${b}`] = P(last, v + thin / 2);
      });

      // 읽은 위치
      const mark = (o, cls) => {
        const u = clamp(this.ease(cls + k, pu(o) - 3), 0, L), a = P(u, -5), b = P(u, V + 5), t1 = P(u - 5, -12), t2 = P(u + 5, -12);
        if (g.wide) this.put(`<path d="M${n1(t1.x)} ${n1(t1.y)}L${n1(t2.x)} ${n1(t2.y)}L${n1(a.x)} ${n1(a.y)}z" class="${cls} fill"/>`);
        this.put(`<path d="M${n1(a.x)} ${n1(a.y)}L${n1(b.x)} ${n1(b.y)}" class="${cls}"/>`);
      };
      mark(pay, 'pay');
      if (ana) mark(s.committed.ana[k], 'ana');

      if (part.electing || part.waiting.length) {
        const a = part.electing ? '새 리더를 뽑는 중' : '다시 보내는 중', b = `주문 서버에 ${part.waiting.length}개 대기`;
        if (g.wide) { this.rect(X + 8, Y + 4, 272, V - 8, 'rx="6" fill="#fff"'); this.text(X + 20, Y + V / 2 + 5, `${a} · ${b}`, 'name red'); }
        else { this.rect(X + 3, Y + 60, V - 6, 62, 'rx="6" fill="#fff"'); ['리더', part.electing ? '뽑는 중' : '교체됨', `${part.waiting.length}개 대기`].forEach((t, i) => this.text(X + V / 2, Y + 78 + i * 18, t, 'tiny mid red')); }
      }
    });
  }

  // 한 줄로 이어지는 큐나 스트림
  strip(x, y, w, title, note, cells, key, from) {
    const g = this.g, tw = g.wide ? 56 : 48, th = g.wide ? 36 : 30, cw = tw + 6, n = Math.floor((w - 6) / cw), cy = y + th / 2;
    const inlet = g.wide ? { x, y: cy } : { x: x + w / 2, y: y - 3 }, outlet = g.wide ? { x: x + w, y: cy } : { x: x + w / 2, y: y + th + 3 };
    if (from) this.ribbon(from, inlet, { hue: this.hue('prod', key === 's' ? 'stream' : 'none') });
    this.rect(x, y - 3, w, th + 6, 'rx="9" class="lane"');
    this.text(x, y - 14, title, 'b halo'); this.text(x + w, y - 14, note, 'sub end halo');
    cells.slice(0, cells.length > n ? n - 1 : n).forEach((c, i) => {
      const cx = this.ease(key + c.m.id, x + 3 + i * cw);
      this.cell(cx, y, tw, th, c.m, { done: c.done, ring: c.ring });
      if (c.tag) this.text(cx + tw / 2, y + th + 19, c.tag, 'tiny mid halo ' + (c.ring ? 'red' : ''));
    });
    cells.forEach((c, i) => { this.at[c.key] = { x: x + 3 + Math.min(i, n - 1) * cw + tw / 2, y: cy, via: outlet }; });
    if (!cells.length) this.text(x + w / 2, cy + 5, '비어 있음', 'sub mid');
    if (cells.length > n) this.more(x + w - 24, cy, cells.length - n + 1);
    return { inlet, outlet, tail: { x: x + 3 + Math.min(cells.length, n - 1) * cw + tw / 2, y: cy, via: inlet } };
  }
  hint(x, y, lines) { lines.forEach((l, i) => this.text(x, y + i * 21, l, 'sub halo')); }

  // ── RabbitMQ: 익스체인지 → 큐 ──
  rabbit(g) {
    const s = this.sim, teams = Object.keys(s.queues), two = teams.length > 1;
    const ex = g.wide ? { x: g.x + 24, y: 252 } : { x: g.W / 2, y: 136 };
    this.ribbon(this.at.prod, ex, { hue: this.hue('prod', 'exchange') });
    this.outs = {};
    teams.forEach((t, i) => {
      const x = g.wide ? g.x + 130 : g.x, y = g.wide ? 234 + (two ? (i ? 72 : -72) : 0) : 214 + i * 92;
      const waiting = s.queues[t].filter(q => !q.to).length;
      const r = this.strip(x, y, g.wide ? g.w - 130 : g.w, t === 'pay' ? '결제팀 큐' : '분석팀 큐', `대기 ${waiting}`, s.queues[t].map(q => ({
        m: q.m, key: `q:${t}:${q.m.id}`, done: !!q.to, ring: q.again ? '#d93636' : '', tag: q.again ? '재전달' : q.to ? '처리 중' : '',
      })), 'r' + t, i && !g.wide ? null : ex);
      this.outs[t] = r.outlet;
    });
    this.put(`<circle cx="${n1(ex.x)}" cy="${ex.y}" r="24" class="node"/>`);
    this.text(ex.x + (g.wide ? 0 : 34), ex.y + (g.wide ? 48 : 5), '익스체인지', 'name halo ' + (g.wide ? 'mid' : ''));
    this.put(`<path d="M${n1(ex.x - 8)} ${ex.y}h16m-6 -6l6 6l-6 6" class="arrow"/>`);
    this.at.exchange = ex;
    if (g.wide) this.hint(g.x + 130, two ? 436 : 326, ['처리 완료(ack)를 받으면 큐에서 지웁니다.', '한 큐를 여러 컨슈머가 나눠 가져갑니다.']);
  }

  // ── Redis Streams ──
  stream(g) {
    const s = this.sim, y = g.wide ? 234 : 164, n = Math.floor((g.w - 6) / (g.wide ? 62 : 54));
    const from = Math.max(0, Math.min(s.cursor.pay, s.entries.length - n + 1) - 3), before = s.entries.slice(0, from);
    const r = this.strip(g.x, y, g.w, '스트림 orders', `전체 ${s.entries.length}`, s.entries.slice(from).map((m, i) => {
      const p = s.pending.get('pay' + m.id), stuck = p && !p.by.alive;
      return { m, key: 'e:' + m.id, done: from + i < s.cursor.pay, ring: stuck ? '#d93636' : '', tag: stuck ? '방치됨' : p ? '처리 중' : '' };
    }), 's', this.at.prod);
    before.forEach(m => { this.at['e:' + m.id] = { x: g.x + 10, y: r.inlet.y, via: r.outlet }; });
    this.at.stream = r.tail;
    const py = g.wide ? 316 : 250, pw = g.wide ? Math.min(420, g.w) : g.w, stuck = s.stuck();
    this.rect(g.x, py, pw, 56, `rx="10" class="${stuck ? 'dead' : 'box'}"`);
    this.text(g.x + 14, py + 24, '대기 목록 (PEL)', 'name ' + (stuck ? 'red' : ''));
    this.text(g.x + 14, py + 44, stuck ? `주인 없음 ${stuck}개` : `완료 표시를 기다림 ${s.pending.size}개`, 'sub ' + (stuck ? 'red' : ''));
    if (stuck) {
      this.put('<g class="hit" data-act="claim">'); this.rect(g.x + pw - 126, py + 8, 118, 40, 'rx="20" fill="#15181f"');
      this.text(g.x + pw - 67, py + 33, 'XAUTOCLAIM', 'id'); this.put('</g>');
    }
    this.outs = { pay: r.outlet, ana: r.outlet };
    if (g.wide) this.hint(g.x, 398, ['읽어도 기록은 남습니다.', '한 스트림을 여러 컨슈머가 나눠 가져갑니다.']);
  }

  // ── Redis Pub/Sub ──
  pubsub(g) {
    const c = g.wide ? { x: g.x + g.w / 2, y: 252 } : { x: g.W / 2, y: 230 };
    this.ribbon(this.at.prod, c, { hue: this.hue('prod', 'channel') });
    if (g.wide) this.rect(c.x - 9, c.y - 110, 18, 220, 'rx="9" class="channel"'); else this.rect(c.x - 120, c.y - 9, 240, 18, 'rx="9" class="channel"');
    this.text(c.x, c.y - (g.wide ? 146 : 46), '채널 orders', 'b mid halo');
    this.text(c.x, c.y - (g.wide ? 125 : 26), '저장하지 않고 통과', 'sub mid halo');
    this.at.channel = c;
    this.outs = { pay: c, ana: c };
    if (this.sim.lost) this.text(c.x, c.y + (g.wide ? 138 : 36), `사라진 메시지 ${this.sim.lost}개`, 'name mid red halo');
  }

  consumers(g) {
    const s = this.sim;
    if (g.wide) this.text(g.W - 190, 24, s.kind === 'pubsub' ? '구독자' : '컨슈머', 'sub');
    const spread = (i, n) => (i - (n - 1) / 2) * Math.min(12, 34 / n);
    const fan = (o, i) => { const d = spread(i, s.members.length); return s.kind === 'pubsub' ? { x: o.x + (g.wide ? 0 : d * 4), y: o.y + (g.wide ? d * 4 : 0) } : { x: o.x + (g.wide ? 0 : d * 2), y: o.y + (g.wide ? d : 0) }; };
    s.members.forEach((c, i) => {
      const spot = g.cons(i), { w, h } = spot, x = this.ease('cx' + c.name + g.wide, spot.x), y = this.ease('cy' + c.name + g.wide, spot.y);
      const dead = !c.alive, b = c.busy, working = b && s.t >= b.from, hue = b ? color(b.m.order) : '', cy = y + h / 2;
      const parts = s.kind === 'kafka' ? s.owner[c.group].flatMap((o, p) => o === c ? [p] : []) : null, idle = parts && !parts.length;
      const inlet = g.wide ? { x, y: cy } : { x: x + w / 2, y }, cls = dead ? 'ribbon cut' : 'ribbon', width = g.wide ? 18 : 14;
      if (parts) for (const p of parts) this.ribbon(g.wide ? { x: g.x + g.w, y: 108 + p * 130 + 18 } : { x: g.x + p * (g.col + 12) + g.band / 2, y: 164 + 6 * g.pitch + 4 }, inlet, { cls, width, hue: b?.p === p ? hue : '' });
      else this.ribbon(fan(this.outs[c.group], i), inlet, { cls, width, hue: s.kind === 'pubsub' ? this.hue('channel', 'c:' + c.name) : hue });
      this.put(`<g class="${dead ? '' : 'hit'}" data-act="kill" data-id="${c.name}">`);
      this.rect(x, y, w, h, `rx="10" class="${dead ? 'dead' : idle ? 'idle' : 'box'}" ${working ? `style="stroke:${hue}"` : ''}`);
      if (working) this.rect(x, y, w * Math.min(1, (s.t - b.from) / (b.until - b.from)), h, `rx="10" fill="${hue}" opacity=".16"`);
      const pad = g.wide ? 14 : 10;
      this.text(x + pad, y + h / 2 - 4, c.name, 'b ' + (dead ? 'red' : c.group === 'ana' ? 'gold' : idle ? 'faint' : ''));
      let note = dead ? '응답 없음' : working ? s.name(b.m) : idle ? '할 일 없음' : '기다리는 중';
      if (dead && s.kind === 'kafka') note = `${g.wide ? '만료까지 ' : ''}${Math.max(0, Math.ceil((SESSION - (s.t - c.diedAt)) / SESSION * 45))}초${g.wide ? '' : ' 남음'}`;
      this.text(x + pad, y + h / 2 + 16, note, dead ? 'sub red' : working ? 'now' : 'sub', working ? `style="fill:${hue}"` : '');
      if (parts?.length && (g.wide || parts.length < 3)) this.text(x + w - pad, y + h / 2 - 4, parts.map(p => 'P' + p).join(' '), 'tiny end');
      this.put('</g>');
      this.at['c:' + c.name] = g.wide ? { x: x - 18, y: cy } : { x: x + w / 2, y: y - 12 };
    });
  }

  // 메시지가 지금 있어야 할 자리. 칸 안에서는 곧게, 칸 밖에서는 띠를 따라 움직입니다
  place(a, b, copy, k) {
    k = clamp(k, 0, 1); k = k * k * (3 - 2 * k);
    if (copy) return mix(a, b, k);
    if (a.via) return k < 0.22 ? mix(a, a.via, k / 0.22) : this.curve(a.via, b).on((k - 0.22) / 0.78);
    if (b.via) return k > 0.72 ? mix(b.via, b, (k - 0.72) / 0.28) : this.curve(a, b.via).on(k / 0.72);
    return this.curve(a, b).on(k);
  }
  flying() {
    const w = this.g.wide ? 56 : 48, h = this.g.wide ? 32 : 27;
    for (const f of this.sim.flies) {
      // 목적지가 움직여도 자연스럽게 이어지도록 출발점은 처음 본 자리를 씁니다
      if (!this.seen.has(f)) this.seen.set(f, this.at[f.from + '>' + f.to] || this.at[f.from]);
      const a = this.seen.get(f), b = this.at[f.to];
      if (!a || !b) continue;
      const copy = f.cls === 'copy', p = this.place(a, b, copy, (this.sim.t - f.t0) / (f.t1 - f.t0));
      if (copy) this.put(`<circle cx="${n1(p.x)}" cy="${n1(p.y)}" r="5" fill="${color(f.msg.order)}" stroke="#fff" stroke-width="1.5"/>`);
      else this.cell(p.x - w / 2, p.y - h / 2, w, h, f.msg, { lift: true });
    }
    if (this.seen.size > 200) for (const f of this.seen.keys()) if (!this.sim.flies.includes(f)) this.seen.delete(f);
  }
}
