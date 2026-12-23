// sim.js의 상태를 SVG로 그립니다. 폭이 좁으면 위에서 아래로, 넓으면 왼쪽에서 오른쪽으로 흐릅니다.
'use strict';

const HUES = ['#2357d9', '#d9480f', '#0b8a5f', '#8b3fd1', '#b8860b', '#c2255c', '#0c7d9d', '#5f6b1f'];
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

  wide(W) {
    const cw = 206;
    return {
      wide: true, W, H: 470, prod: { x: 14, y: 195, w: 104, h: 74 },
      mid: { x: 176, y: 14, w: W - 176 - cw - 74 },
      cons: i => ({ x: W - cw - 10, y: 14 + i * 65, w: cw, h: 56 }),
    };
  }
  tall(W) {
    const n = 2, cw = (W - 20 - (n - 1) * 8) / n, y0 = 434;
    return {
      wide: false, W, H: y0 + Math.max(2, Math.ceil(this.sim.members.length / n)) * 62 + 4, prod: { x: W / 2 - 62, y: 8, w: 124, h: 40 },
      mid: { x: 10, y: 84, w: W - 20 },
      cons: i => ({ x: 10 + (i % n) * (cw + 8), y: y0 + Math.floor(i / n) * 62, w: cw, h: 54 }),
    };
  }

  put(s) { this.out.push(s); }
  rect(x, y, w, h, attr) { this.put(`<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${Math.max(0, w).toFixed(1)}" height="${h}" ${attr}/>`); }
  text(x, y, s, cls = '', attr = '') { this.put(`<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" class="${cls}" ${attr}>${esc(s)}</text>`); }
  cell(x, y, m, { w = 36, h = 26, op = 1, dash = false, ring = '' } = {}) {
    const c = color(m.order);
    this.put(`<g opacity="${op}"><rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${w}" height="${h}" rx="5" fill="${dash ? '#ffffff' : c}" stroke="${ring || c}" stroke-width="${ring ? 3 : 1.6}" ${dash ? 'stroke-dasharray="4 3"' : ''}/>`
      + `<text x="${(x + w / 2).toFixed(1)}" y="${(y + h / 2 + 4.3).toFixed(1)}" class="id" fill="${dash ? c : '#ffffff'}">${m.order}-${m.step + 1}</text></g>`);
  }

  producer(g) {
    const { x, y, w, h } = g.prod;
    this.rect(x, y, w, h, 'rx="10" class="box"');
    this.text(x + w / 2, y + (g.wide ? 32 : 18), '프로듀서', 'b mid');
    this.text(x + w / 2, y + (g.wide ? 52 : 33), '주문 서버', 'sub mid');
    this.at.prod = g.wide ? { x: x + w, y: y + h / 2 } : { x: x + w / 2, y: y + h };
  }

  // ── 카프카: 파티션 3개 × 복제본 3개 ──
  kafka(g) {
    const s = this.sim, { x, y, w } = g.mid, lab = g.wide ? 92 : 62;
    const bw = (w - 16) / 3;
    s.brokers.forEach((b, i) => {
      const bx = x + i * (bw + 8), leads = s.parts.filter(p => p.leader === b.id && !p.electing).map(p => 'P' + p.p).join(' ');
      this.put(`<g class="hit" data-act="${b.up ? 'broker-kill' : 'broker-up'}" data-id="${b.id}">`);
      this.rect(bx, y, bw, 40, `rx="8" class="${b.up ? 'broker' : 'dead'}"`);
      this.text(bx + 10, y + 17, 'kafka' + b.id, 'b ' + (b.up ? '' : 'red'));
      this.text(bx + 10, y + 32, b.up ? (leads ? '리더 ' + leads : '복제본만') : '멈춤', 'sub ' + (b.up ? '' : 'red'));
      if (g.wide) this.text(bx + bw - 10, y + 24, b.up ? '눌러서 멈추기' : '눌러서 되살리기', 'tiny end');
      this.put('</g>');
    });
    const top = y + 58, gap = g.wide ? 130 : 96, lh = g.wide ? 30 : 26, fh = g.wide ? 13 : 9;
    s.parts.forEach((part, k) => {
      const ly = top + k * gap, lx = x + lab, lw = w - lab, cw = g.wide ? 42 : 38, n = Math.floor((lw - 6) / cw);
      const up = s.brokers[part.leader - 1].up;
      const low = s.members.some(c => c.group === 'ana') ? Math.min(s.committed.pay[k], s.committed.ana[k]) : s.committed.pay[k];
      const start = this.ease('v' + k, Math.max(0, Math.min(part.log.length - n, Math.max(0, low - 2))));
      const hidden = part.log.length - Math.floor(start) - n;
      const px = o => lx + 4 + (o - start) * cw, vis = o => px(o) > lx - 2 && px(o) + cw - 6 <= lx + lw + 1 - (hidden > 0 ? 36 : 0);
      this.text(x, ly + 13, '파티션 ' + k, 'b');
      this.text(x, ly + 27, part.electing ? '리더 없음' : (g.wide ? '리더 ' : '') + 'kafka' + part.leader, 'sub ' + (up ? 'lead' : 'red'));
      this.rect(lx, ly - 2, lw, lh + 4, `rx="6" class="${up ? 'lane' : 'dead'}"`);
      const hw = s.readable(part);
      part.log.forEach((m, o) => vis(o) && this.cell(px(o), ly + 1, m, { w: cw - 6, h: lh - 2, dash: o >= hw, op: !up ? 0.3 : o < s.committed.pay[k] ? 0.38 : 1 }));
      part.log.forEach((m, o) => { this.at[`cell:${k}:${o}`] = { x: Math.max(lx, Math.min(lx + lw - cw, px(o))) + cw / 2 - 3, y: ly + lh / 2 }; });
      this.at['lane:' + k] = { x: Math.min(lx + lw - 20, px(part.log.length) + cw / 2 - 3), y: ly + lh / 2 };
      if (hidden > 0) { this.rect(lx + lw - 34, ly + 4, 32, lh - 8, 'rx="8" fill="#1b1f27"'); this.text(lx + lw - 18, ly + lh / 2 + 4, '+' + (hidden + 1), 'id', 'fill="#fff"'); }
      if (part.electing || part.waiting.length) {
        const note = part.electing ? `리더를 뽑는 중 · 프로듀서가 ${part.waiting.length}개를 들고 대기` : `기다리던 ${part.waiting.length}개를 다시 보내는 중`;
        this.rect(lx + 6, ly + 4, Math.min(lw - 12, 226), lh - 8, 'rx="6" fill="#ffffff" stroke="#e99"');
        this.text(lx + 14, ly + lh / 2 + 4, note, 'tiny red');
      }
      // 읽은 위치
      const mark = (o, c, label) => { const mx = Math.max(lx, Math.min(lx + lw, this.ease(label + k, px(o) - 3))); this.put(`<path d="M${mx} ${ly - 3}l-5 -7h10z" fill="${c}"/><path d="M${mx} ${ly - 3}v${lh + 6}" stroke="${c}" stroke-width="2"/>`); };
      mark(s.committed.pay[k], '#1b1f27', 'pay');
      if (s.members.some(c => c.group === 'ana')) mark(s.committed.ana[k], '#c2255c', 'ana');
      this.at[`rep:${k}:${part.leader}`] = { ...this.at['lane:' + k], x: Math.min(lx + lw - 20, px(part.log.length - 1) + cw / 2 - 3) };
      part.replicas.filter(b => b !== part.leader).forEach((b, i) => {
        const fy = ly + lh + 8 + i * (fh + 5), on = s.brokers[b - 1].up;
        this.text(lx - 6, fy + fh - 2, 'kafka' + b, 'tiny end ' + (on ? '' : 'red'));
        this.rect(lx, fy, lw, fh, `rx="4" class="${on ? 'copy' : 'dead'}"`);
        part.log.slice(0, part.copied[b]).forEach((m, o) => vis(o) && this.rect(px(o), fy + 2, cw - 6, fh - 4, `rx="2" fill="${color(m.order)}" opacity="${on ? 0.75 : 0.2}"`));
        this.at[`rep:${k}:${b}`] = { x: Math.min(lx + lw - 20, px(part.log.length - 1) + cw / 2 - 3), y: fy + fh / 2 };
      });
    });
  }

  strip(g, y, title, note, cells, key, { h = 74 } = {}) {
    const { x, w } = g.mid, cw = g.wide ? 42 : 38, n = Math.floor((w - 16) / cw);
    this.rect(x, y, w, h, 'rx="10" class="lane"');
    this.text(x + 10, y + 18, title, 'b');
    this.text(x + w - 10, y + 18, note, 'sub end');
    cells.slice(0, cells.length > n ? n - 1 : n).forEach((c, i) => {
      const cx = this.ease(key + c.m.id, x + 10 + i * cw);
      this.cell(cx, y + 32, c.m, { w: cw - 6, op: c.op ?? 1, dash: c.dash, ring: c.ring });
      if (c.tag) this.text(cx + (cw - 6) / 2, y + 69, c.tag, 'tiny mid ' + (c.tagCls || ''));
    });
    cells.forEach((c, i) => { this.at[c.key] = { x: x + 10 + Math.min(i, n - 1) * cw + (cw - 6) / 2, y: y + 45 }; });
    if (!cells.length) this.text(x + w / 2, y + 50, '비어 있음', 'sub mid');
    if (cells.length > n) { this.rect(x + w - 38, y + 34, 32, 22, 'rx="8" fill="#1b1f27"'); this.text(x + w - 22, y + 49, '+' + (cells.length - n + 1), 'id', 'fill="#fff"'); }
    return { x: x + 10 + Math.min(cells.length, n - 1) * cw + (cw - 6) / 2, y: y + 45 };
  }
  hint(g, y, lines) { lines.forEach((l, i) => this.text(g.mid.x + 2, y + i * 19, l, 'sub')); }

  // ── RabbitMQ: 익스체인지 → 큐 ──
  rabbit(g) {
    const s = this.sim, { x, y, w } = g.mid, cx = g.wide ? x + 52 : x + w / 2, cy = g.wide ? 232 : y + 34;
    this.put(`<path d="M${cx} ${cy - 34}l50 34l-50 34l-50 -34z" class="broker"/>`);
    this.text(cx, cy - 1, '익스', 'b mid'); this.text(cx, cy + 14, '체인지', 'b mid');
    this.at.exchange = { x: cx, y: cy };
    const box = g.wide ? { ...g, mid: { x: x + 128, w: w - 128 } } : g;
    const teams = Object.keys(s.queues), top = g.wide ? 195 - (teams.length - 1) * 60 : y + 92;
    teams.forEach((t, i) => {
      const qy = top + i * (g.wide ? 122 : 92);
      this.put(`<path d="M${cx + (g.wide ? 50 : 0)} ${cy + (g.wide ? 0 : 34)}L${g.wide ? box.mid.x : x + w / 2} ${qy + (g.wide ? 37 : 0)}" class="wire"/>`);
    });
    teams.forEach((t, i) => {
      const qy = top + i * (g.wide ? 122 : 92), waiting = s.queues[t].filter(q => !q.to).length;
      this.strip(box, qy, t === 'pay' ? '결제팀 큐' : '분석팀 큐', `대기 ${waiting}`, s.queues[t].map(q => ({
        m: q.m, key: `q:${t}:${q.m.id}`, op: q.to ? 0.45 : 1, ring: q.again ? '#e03131' : '',
        tag: q.again ? '재전달' : q.to ? '처리 중' : '', tagCls: q.again ? 'red' : '',
      })), 'r' + t);
    });
    this.hint(box, top + teams.length * (g.wide ? 122 : 92) + (g.wide ? -28 : 6), ['처리 완료(ack)를 받으면 큐에서 지웁니다.', '한 큐를 여러 컨슈머가 나눠 가져갑니다.']);
  }

  // ── Redis Streams ──
  stream(g) {
    const s = this.sim, y = g.wide ? 150 : g.mid.y + 20, n = Math.floor((g.mid.w - 16) / (g.wide ? 42 : 38));
    const from = Math.max(0, Math.min(s.cursor.pay, s.entries.length - n + 1) - 3);
    const state = m => s.pending.get('pay' + m.id);
    const cells = s.entries.slice(from).map((m, i) => {
      const p = state(m), stuck = p && !p.by.alive;
      return { m, key: 'e:' + m.id, op: from + i < s.cursor.pay && !p ? 0.38 : 1, ring: stuck ? '#e03131' : '', tag: stuck ? '방치됨' : p ? '처리 중' : '', tagCls: stuck ? 'red' : '' };
    });
    const end = this.strip(g, y, '스트림 orders', `전체 ${s.entries.length}`, cells, 's');
    s.entries.slice(0, from).forEach(m => { this.at['e:' + m.id] = { x: g.mid.x + 10, y: y + 45 }; });
    this.at.stream = end;
    const py = y + 88, stuck = s.stuck();
    this.rect(g.mid.x, py, g.mid.w, 58, `rx="10" class="${stuck ? 'dead' : 'copy'}"`);
    this.text(g.mid.x + 10, py + 22, '대기 목록 (PEL)', 'b ' + (stuck ? 'red' : ''));
    this.text(g.mid.x + 10, py + 42, stuck ? `주인 없는 메시지 ${stuck}개` : `완료 표시를 기다리는 메시지 ${s.pending.size}개`, 'sub ' + (stuck ? 'red' : ''));
    if (stuck) {
      const bx = g.mid.x + g.mid.w - 122;
      this.put('<g class="hit" data-act="claim">'); this.rect(bx, py + 13, 112, 32, 'rx="8" fill="#1b1f27"');
      this.text(bx + 56, py + 33, 'XAUTOCLAIM', 'id', 'fill="#fff"'); this.put('</g>');
    }
    this.hint(g, py + 82, ['읽어도 기록은 남습니다.', '한 스트림을 여러 컨슈머가 나눠 가져갑니다.']);
  }

  // ── Redis Pub/Sub ──
  pubsub(g) {
    const s = this.sim, { x, w } = g.mid, y = g.wide ? 185 : g.mid.y + 40;
    this.rect(x, y, w, 84, 'rx="42" class="channel"');
    this.text(x + w / 2, y + 38, '채널 orders', 'b mid');
    this.text(x + w / 2, y + 58, '저장하지 않고 통과', 'sub mid');
    this.at.channel = { x: x + w / 2, y: y + 42 };
    this.hint(g, y + 112, ['구독자마다 같은 메시지를 모두 받습니다.', '접속하지 않은 구독자의 몫은 사라집니다.']);
    if (s.lost) this.text(x + 2, y + 156, `받지 못하고 사라진 메시지 ${s.lost}개`, 'sub red');
  }

  consumers(g) {
    const s = this.sim;
    s.members.forEach((c, i) => {
      const { x, y, w, h } = g.cons(i), dead = !c.alive, b = c.busy, working = b && s.t >= b.from;
      const parts = s.kind === 'kafka' ? s.owner[c.group].flatMap((o, p) => o === c ? [p] : []) : null;
      const idle = parts && !parts.length;
      const cy = y + h / 2;
      if (g.wide && parts) for (const p of parts) this.put(`<path d="M${g.mid.x + g.mid.w} ${g.mid.y + 58 + p * 130 + 15}C${x - 34} ${g.mid.y + 73 + p * 130} ${x - 34} ${cy} ${x} ${cy}" class="wire ${dead ? 'cut' : ''}"/>`);
      this.put(`<g class="${dead ? '' : 'hit'}" data-act="kill" data-id="${c.name}">`);
      this.rect(x, y, w, h, `rx="10" class="${dead ? 'dead' : c.group === 'ana' ? 'ana' : idle ? 'idle' : 'box'}"`);
      this.text(x + 10, y + 20, c.name, 'b ' + (dead ? 'red' : ''));
      let note = dead ? '응답 없음' : working ? `${s.name(b.m)} 처리` : idle ? '맡은 파티션 없음' : '대기 중';
      if (dead && s.kind === 'kafka') note = `만료까지 ${Math.max(0, Math.ceil((SESSION - (s.t - c.diedAt)) / SESSION * 45))}초`;
      this.text(x + 10, y + 38, note, 'sub ' + (dead ? 'red' : ''));
      if (parts?.length) this.text(x + w - 10, y + 20, parts.map(p => 'P' + p).join(' '), 'tiny end lead');
      if (working) {
        this.rect(x + 10, y + h - 9, w - 20, 4, 'rx="2" fill="#e3e6eb"');
        this.rect(x + 10, y + h - 9, (w - 20) * Math.min(1, (s.t - b.from) / (b.until - b.from)), 4, `rx="2" fill="${color(b.m.order)}"`);
      }
      this.put('</g>');
      this.at['c:' + c.name] = g.wide ? { x: x + 4, y: cy } : { x: x + w / 2, y: y + 6 };
    });
  }

  flying(wide) {
    for (const f of this.sim.flies) {
      // 목적지가 움직여도 자연스럽게 이어지도록 출발점은 처음 본 자리를 씁니다
      if (!this.seen.has(f)) this.seen.set(f, this.at[f.from]);
      const a = this.seen.get(f), b = this.at[f.to];
      if (!a || !b) continue;
      let k = (this.sim.t - f.t0) / (f.t1 - f.t0); k = Math.max(0, Math.min(1, k)); k = k * k * (3 - 2 * k);
      const x = a.x + (b.x - a.x) * k, y = a.y + (b.y - a.y) * k;
      if (f.cls === 'copy') this.put(`<rect x="${(x - 14).toFixed(1)}" y="${(y - 5).toFixed(1)}" width="28" height="10" rx="3" fill="${color(f.msg.order)}" stroke="#fff" stroke-width="1.5"/>`);
      else this.cell(x - 18, y - 13, f.msg, { ring: '#1b1f27' });
    }
    if (this.seen.size > 200) for (const f of this.seen.keys()) if (!this.sim.flies.includes(f)) this.seen.delete(f);
  }
}
