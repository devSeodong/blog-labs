// sim.js의 상태를 SVG로 그립니다. 폭이 좁으면 위에서 아래로, 넓으면 왼쪽에서 오른쪽으로 흐릅니다.
'use strict';

const HUES = ['#7db2ff', '#ff9f5a', '#4fe0a0', '#d59bff', '#ff8ab8', '#5fdcf0', '#b9e769'];
const INK = '#14172b', PAY = '#ffffff', ANA = '#ffd84a', RED = '#ff7b7b';
const color = order => HUES[(order - 1) % HUES.length];
const TITLES = {
  kafka: ['카프카', '파티션에 이어 적고, 읽은 위치를 기억'],
  rabbit: ['RabbitMQ', '큐에서 꺼내 주고, 끝나면 삭제'],
  stream: ['Redis Streams', '기록은 남기고, 완료 표시로 관리'],
  pubsub: ['Redis Pub/Sub', '접속한 사람에게 바로 전달, 저장 없음'],
};
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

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
    const W = this.svg.clientWidth || 340;
    const wide = W >= 700;
    this.at = {};
    this.out = [];
    const g = wide ? this.wide(W) : this.tall(W);
    this.producer(g);
    this[this.sim.kind](g);
    this.consumers(g);
    this.flying(wide);
    if (this.h !== g.H || this.w !== W) {
      this.svg.setAttribute('viewBox', `0 0 ${W} ${g.H}`);
      this.svg.style.height = g.H + 'px';
      this.h = g.H; this.w = W;
    }
    this.svg.innerHTML = this.out.join('');
  }

  // 컨슈머가 셋 이하면 파티션 높이에 맞추고, 많으면 촘촘히 쌓습니다
  wide(W) {
    const cw = 226, n = this.sim.members.length, few = n <= 3, x = 178;
    return {
      wide: true, W, H: 520, pitch: 64, tile: 40, prod: { x: 4, y: 206, w: 112, h: 84 },
      mid: { x, y: 4, w: W - x - cw - 84 },
      cons: i => ({ x: W - cw - 4, y: few ? 70 + i * 142 + (3 - n) * 71 * (this.sim.kind !== 'kafka') : 4 + i * 72, w: cw, h: 64 }),
    };
  }
  tall(W) {
    const n = 2, cw = (W - 10) / n, y0 = 456;
    return {
      wide: false, W, H: y0 + Math.max(2, Math.ceil(this.sim.members.length / n)) * 72, pitch: 52, tile: 30, prod: { x: W / 2 - 74, y: 2, w: 148, h: 46 },
      mid: { x: 1, y: 76, w: W - 2 },
      cons: i => ({ x: 1 + (i % n) * (cw + 8), y: y0 + Math.floor(i / n) * 72, w: cw, h: 64 }),
    };
  }

  put(s) { this.out.push(s); }
  rect(x, y, w, h, attr) { this.put(`<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${Math.max(0, w).toFixed(1)}" height="${h}" ${attr}/>`); }
  text(x, y, s, cls = '', attr = '') { this.put(`<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" class="${cls}" ${attr}>${esc(s)}</text>`); }
  cell(x, y, m, { w = 46, h = 30, op = 1, dash = false, ring = '' } = {}) {
    const c = color(m.order);
    const done = op < 0.5;          // 처리가 끝난 메시지는 테두리와 글자만 남깁니다
    this.put(`<g opacity="${done ? 0.7 : op}"><rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${w}" height="${h}" rx="7" fill="${dash || done ? INK : c}" stroke="${ring || c}" stroke-width="${ring ? 3 : done ? 1 : 1.6}" ${dash ? 'stroke-dasharray="4 3"' : ''}/>`
      + `<text x="${(x + w / 2).toFixed(1)}" y="${(y + h / 2 + 4.8).toFixed(1)}" class="id ${w > 50 ? 'big' : ''}" style="fill:${dash || done ? c : INK}">${m.order} ${STEPS[m.step]}</text></g>`);
  }
  more(x, y, n) { this.rect(x, y, 40, 24, 'rx="12" fill="#ffffff"'); this.text(x + 20, y + 17, '+' + n, 'id', `style="fill:${INK}"`); }

  producer(g) {
    const { x, y, w, h } = g.prod;
    this.rect(x, y, w, h, `rx="${g.wide ? 14 : 23}" fill="#ffffff"`);
    if (g.wide) { this.text(x + w / 2, y + 38, '주문 서버', 'b mid', `style="fill:${INK}"`); this.text(x + w / 2, y + 59, '프로듀서', 'sub mid', 'style="fill:#565e80"'); }
    else this.text(x + w / 2, y + 29, '주문 서버', 'b mid', `style="fill:${INK}"`);
    this.at.prod = g.wide ? { x: x + w, y: y + h / 2 } : { x: x + w / 2, y: y + h };
  }

  // ── 카프카: 파티션 3개 × 복제본 3개 ──
  kafka(g) {
    const s = this.sim, { x, y, w } = g.mid, lab = g.wide ? 106 : 68;
    const bw = (w - 16) / 3;
    s.brokers.forEach((b, i) => {
      const bx = x + i * (bw + 8), leads = s.parts.filter(p => p.leader === b.id && !p.electing).map(p => 'P' + p.p).join(' ');
      this.put(`<g class="hit" data-act="${b.up ? 'broker-kill' : 'broker-up'}" data-id="${b.id}">`);
      this.rect(bx, y, bw, 46, `rx="10" class="${b.up ? 'broker' : 'dead'}"`);
      this.text(bx + 12, y + 20, 'kafka' + b.id, 'b ' + (b.up ? '' : 'red'));
      this.text(bx + 12, y + 37, b.up ? (leads ? '리더 ' + leads : '복제본만') : '멈춤', 'sub ' + (b.up ? '' : 'red'));
      if (bw > 190) this.text(bx + bw - 12, y + 28, b.up ? '눌러서 멈추기' : '눌러서 되살리기', 'tiny end');
      this.put('</g>');
    });
    const top = y + (g.wide ? 76 : 66), gap = g.wide ? 142 : 104, lh = g.tile + 6, fh = g.wide ? 16 : 11;
    s.parts.forEach((part, k) => {
      const ly = top + k * gap, lx = x + lab, lw = w - lab, cw = g.pitch, n = Math.floor((lw - 6) / cw);
      const up = s.brokers[part.leader - 1].up;
      const low = s.members.some(c => c.group === 'ana') ? Math.min(s.committed.pay[k], s.committed.ana[k]) : s.committed.pay[k];
      const start = this.ease('v' + k, Math.max(0, Math.min(part.log.length - n, Math.max(0, low - 2))));
      const hidden = part.log.length - Math.floor(start) - n;
      const px = o => lx + 4 + (o - start) * cw, vis = o => px(o) > lx - 2 && px(o) + cw - 6 <= lx + lw + 1 - (hidden > 0 ? 44 : 0);
      this.text(x, ly + (g.wide ? 19 : 14), '파티션 ' + k, 'b');
      this.text(x, ly + (g.wide ? 38 : 31), part.electing ? '리더 없음' : (g.wide ? '리더 ' : '') + 'kafka' + part.leader, 'sub ' + (up ? 'lead' : 'red'));
      this.rect(lx, ly - 2, lw, lh + 4, `rx="6" class="${up ? 'lane' : 'dead'}"`);
      const hw = s.readable(part);
      part.log.forEach((m, o) => vis(o) && this.cell(px(o), ly + 1, m, { w: cw - 6, h: lh - 2, dash: o >= hw, op: !up ? 0.3 : o < s.committed.pay[k] ? 0.38 : 1 }));
      part.log.forEach((m, o) => { this.at[`cell:${k}:${o}`] = { x: Math.max(lx, Math.min(lx + lw - cw, px(o))) + cw / 2 - 3, y: ly + lh / 2 }; });
      this.at['lane:' + k] = { x: Math.min(lx + lw - 20, px(part.log.length) + cw / 2 - 3), y: ly + lh / 2 };
      if (hidden > 0) this.more(lx + lw - 43, ly + lh / 2 - 12, hidden + 1);
      if (part.electing || part.waiting.length) {
        const note = part.electing ? `새 리더 뽑는 중 · 주문 서버에 ${part.waiting.length}개 대기` : `기다리던 ${part.waiting.length}개를 다시 보내는 중`;
        this.rect(lx + 6, ly + 4, Math.min(lw - 12, 290), lh - 8, 'rx="7" class="dead"');
        this.text(lx + 14, ly + lh / 2 + 4, note, 'tiny red');
      }
      // 읽은 위치
      const mark = (o, c, label) => { const mx = Math.max(lx, Math.min(lx + lw, this.ease(label + k, px(o) - 3))); this.put(`<path d="M${mx} ${ly - 3}l-7 -9h14z" fill="${c}"/><path d="M${mx} ${ly - 3}v${lh + 6}" stroke="${c}" stroke-width="3"/>`); };
      mark(s.committed.pay[k], PAY, 'pay');
      if (s.members.some(c => c.group === 'ana')) mark(s.committed.ana[k], ANA, 'ana');
      this.at[`rep:${k}:${part.leader}`] = { ...this.at['lane:' + k], x: Math.min(lx + lw - 20, px(part.log.length - 1) + cw / 2 - 3) };
      part.replicas.filter(b => b !== part.leader).forEach((b, i) => {
        const fy = ly + lh + 9 + i * (fh + 6), on = s.brokers[b - 1].up;
        this.text(lx - 8, fy + fh - (g.wide ? 3 : 1), 'kafka' + b, 'tiny end ' + (on ? '' : 'red'));
        this.rect(lx, fy, lw, fh, `rx="4" class="${on ? 'copy' : 'dead'}"`);
        part.log.slice(0, part.copied[b]).forEach((m, o) => vis(o) && this.rect(px(o), fy + 2, cw - 6, fh - 4, `rx="2" fill="${color(m.order)}" opacity="${on ? 0.75 : 0.2}"`));
        this.at[`rep:${k}:${b}`] = { x: Math.min(lx + lw - 20, px(part.log.length - 1) + cw / 2 - 3), y: fy + fh / 2 };
      });
    });
  }

  strip(g, y, title, note, cells, key) {
    const { x, w } = g.mid, cw = g.pitch, th = g.tile, n = Math.floor((w - 16) / cw), cy = y + 36, h = th + 64;
    this.rect(x, y, w, h, 'rx="12" class="lane"');
    this.text(x + 12, y + 23, title, 'b');
    this.text(x + w - 12, y + 23, note, 'sub end');
    cells.slice(0, cells.length > n ? n - 1 : n).forEach((c, i) => {
      const cx = this.ease(key + c.m.id, x + 10 + i * cw);
      this.cell(cx, cy, c.m, { w: cw - 6, h: th, op: c.op ?? 1, dash: c.dash, ring: c.ring });
      if (c.tag) this.text(cx + (cw - 6) / 2, cy + th + 17, c.tag, 'tiny mid ' + (c.tagCls || ''));
    });
    cells.forEach((c, i) => { this.at[c.key] = { x: x + 10 + Math.min(i, n - 1) * cw + (cw - 6) / 2, y: cy + th / 2 }; });
    if (!cells.length) this.text(x + w / 2, cy + th / 2 + 5, '비어 있음', 'sub mid');
    if (cells.length > n) this.more(x + w - 48, cy + th / 2 - 12, cells.length - n + 1);
    return { x: x + 10 + Math.min(cells.length, n - 1) * cw + (cw - 6) / 2, y: cy + th / 2 };
  }
  hint(g, y, lines) { lines.forEach((l, i) => this.text(g.mid.x + 2, y + i * 21, l, 'sub')); }

  // ── RabbitMQ: 익스체인지 → 큐 ──
  rabbit(g) {
    const s = this.sim, { x, y, w } = g.mid, cx = g.wide ? x + 56 : x + w / 2, cy = g.wide ? 248 : y + 36, step = g.wide ? 130 : 104;
    this.put(`<path d="M${cx} ${cy - 36}l56 36l-56 36l-56 -36z" class="broker"/>`);
    this.text(cx, cy - 2, '익스', 'b mid'); this.text(cx, cy + 16, '체인지', 'b mid');
    this.at.exchange = { x: cx, y: cy };
    const box = g.wide ? { ...g, mid: { x: x + 140, w: w - 140 } } : g;
    const teams = Object.keys(s.queues), top = g.wide ? 196 - (teams.length - 1) * 65 : y + 88;
    teams.forEach((t, i) => {
      const qy = top + i * step;
      this.put(`<path d="M${cx + (g.wide ? 56 : 0)} ${cy + (g.wide ? 0 : 36)}L${g.wide ? box.mid.x : x + w / 2} ${qy + (g.wide ? 52 : 0)}" class="wire"/>`);
    });
    teams.forEach((t, i) => {
      const qy = top + i * step, waiting = s.queues[t].filter(q => !q.to).length;
      this.strip(box, qy, t === 'pay' ? '결제팀 큐' : '분석팀 큐', `대기 ${waiting}`, s.queues[t].map(q => ({
        m: q.m, key: `q:${t}:${q.m.id}`, op: q.to ? 0.45 : 1, ring: q.again ? RED : '',
        tag: q.again ? '재전달' : q.to ? '처리 중' : '', tagCls: q.again ? 'red' : '',
      })), 'r' + t);
    });
    this.hint(box, top + teams.length * step + (g.wide ? 0 : 10), ['처리 완료(ack)를 받으면 큐에서 지웁니다.', '한 큐를 여러 컨슈머가 나눠 가져갑니다.']);
  }

  // ── Redis Streams ──
  stream(g) {
    const s = this.sim, y = g.wide ? 130 : g.mid.y + 16, h = g.tile + 64, n = Math.floor((g.mid.w - 16) / g.pitch);
    const from = Math.max(0, Math.min(s.cursor.pay, s.entries.length - n + 1) - 3);
    const state = m => s.pending.get('pay' + m.id);
    const cells = s.entries.slice(from).map((m, i) => {
      const p = state(m), stuck = p && !p.by.alive;
      return { m, key: 'e:' + m.id, op: from + i < s.cursor.pay && !p ? 0.38 : 1, ring: stuck ? RED : '', tag: stuck ? '방치됨' : p ? '처리 중' : '', tagCls: stuck ? 'red' : '' };
    });
    const end = this.strip(g, y, '스트림 orders', `전체 ${s.entries.length}`, cells, 's');
    s.entries.slice(0, from).forEach(m => { this.at['e:' + m.id] = { x: g.mid.x + 10, y: y + 36 + g.tile / 2 }; });
    this.at.stream = end;
    const py = y + h + 14, stuck = s.stuck();
    this.rect(g.mid.x, py, g.mid.w, 66, `rx="12" class="${stuck ? 'dead' : 'copy'}"`);
    this.text(g.mid.x + 12, py + 26, '대기 목록 (PEL)', 'b ' + (stuck ? 'red' : ''));
    this.text(g.mid.x + 12, py + 48, stuck ? `주인 없음 ${stuck}개` : `완료 표시를 기다림 ${s.pending.size}개`, 'sub ' + (stuck ? 'red' : ''));
    if (stuck) {
      const bx = g.mid.x + g.mid.w - 132;
      this.put('<g class="hit" data-act="claim">'); this.rect(bx, py + 12, 120, 42, 'rx="10" fill="#ffd84a"');
      this.text(bx + 60, py + 38, 'XAUTOCLAIM', 'id', `style="fill:${INK}"`); this.put('</g>');
    }
    this.hint(g, py + 92, ['읽어도 기록은 남습니다.', '한 스트림을 여러 컨슈머가 나눠 가져갑니다.']);
  }

  // ── Redis Pub/Sub ──
  pubsub(g) {
    const s = this.sim, { x, w } = g.mid, y = g.wide ? 196 : g.mid.y + 50;
    this.rect(x, y, w, 104, 'rx="52" class="channel"');
    this.text(x + w / 2, y + 48, '채널 orders', 'b mid');
    this.text(x + w / 2, y + 70, '저장하지 않고 통과', 'sub mid');
    this.at.channel = { x: x + w / 2, y: y + 52 };
    this.hint(g, y + 134, ['구독자마다 같은 메시지를 모두 받습니다.', '접속하지 않은 구독자의 몫은 사라집니다.']);
    if (s.lost) this.text(x + 2, y + 184, `받지 못하고 사라진 메시지 ${s.lost}개`, 'sub red');
  }

  consumers(g) {
    const s = this.sim;
    s.members.forEach((c, i) => {
      const spot = g.cons(i), { x, w, h } = spot, y = this.ease('cy' + c.name + g.wide, spot.y), dead = !c.alive, b = c.busy, working = b && s.t >= b.from;
      const parts = s.kind === 'kafka' ? s.owner[c.group].flatMap((o, p) => o === c ? [p] : []) : null;
      const idle = parts && !parts.length, cy = y + h / 2, hue = working ? color(b.m.order) : '';
      const wire = (p, x0, y0) => this.put(`<path d="M${x0} ${y0}C${(x0 + x) / 2} ${y0} ${(x0 + x) / 2} ${cy} ${x} ${cy}" class="wire ${dead ? 'cut' : ''}" ${hue && (p === null || b.p === p) ? `style="stroke:${hue};stroke-width:4"` : ''}/>`);
      if (g.wide && parts) for (const p of parts) wire(p, g.mid.x + g.mid.w, g.mid.y + 76 + p * 142 + g.tile / 2 + 3);
      this.put(`<g class="${dead ? '' : 'hit'}" data-act="kill" data-id="${c.name}">`);
      this.rect(x, y, w, h, `rx="12" class="${dead ? 'dead' : c.group === 'ana' ? 'ana' : idle ? 'idle' : 'box'}" ${hue ? `style="stroke:${hue};stroke-width:2.5"` : ''}`);
      if (working) this.rect(x, y, w * Math.min(1, (s.t - b.from) / (b.until - b.from)), h, `rx="12" fill="${hue}" opacity=".28"`);
      this.text(x + 14, y + 26, c.name, 'b ' + (dead ? 'red' : ''));
      let note = dead ? '응답 없음' : working ? s.name(b.m) : idle ? '할 일 없음' : '기다리는 중';
      if (dead && s.kind === 'kafka') note = `만료까지 ${Math.max(0, Math.ceil((SESSION - (s.t - c.diedAt)) / SESSION * 45))}초`;
      this.text(x + 14, y + 47, note, dead ? 'sub red' : working ? 'now' : 'sub');
      if (parts?.length) this.text(x + w - 12, y + 26, parts.map(p => 'P' + p).join(' '), 'sub end');
      this.put('</g>');
      this.at['c:' + c.name] = g.wide ? { x: x + 8, y: cy } : { x: x + w / 2, y: y + 10 };
    });
  }

  flying(wide) {
    for (const f of this.sim.flies) {
      // 목적지가 움직여도 자연스럽게 이어지도록 출발점은 처음 본 자리를 씁니다
      if (!this.seen.has(f)) this.seen.set(f, this.at[f.from]);
      const a = this.seen.get(f), b = this.at[f.to];
      if (!a || !b) continue;
      const pos = back => {
        let k = (this.sim.t - back - f.t0) / (f.t1 - f.t0); k = Math.max(0, Math.min(1, k)); k = k * k * (3 - 2 * k);
        return [a.x + (b.x - a.x) * k, a.y + (b.y - a.y) * k];
      };
      const [x, y] = pos(0), [tx, ty] = pos(130), c = color(f.msg.order), copy = f.cls === 'copy';
      this.put(`<path d="M${tx.toFixed(1)} ${ty.toFixed(1)}L${x.toFixed(1)} ${y.toFixed(1)}" stroke="${c}" stroke-width="${copy ? 8 : 20}" stroke-linecap="round" opacity=".3"/>`);
      if (copy) this.rect(x - 18, y - 6, 36, 12, `rx="4" fill="${c}" stroke="#ffffff" stroke-width="1.5"`);
      else this.cell(x - (wide ? 29 : 23), y - (wide ? 20 : 15), f.msg, { w: wide ? 58 : 46, h: wide ? 40 : 30, ring: '#ffffff' });
    }
    if (this.seen.size > 200) for (const f of this.seen.keys()) if (!this.sim.flies.includes(f)) this.seen.delete(f);
  }
}
