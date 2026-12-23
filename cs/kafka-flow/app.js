// 버튼과 따라 해 보기 시나리오
'use strict';

const $ = id => document.getElementById(id);
const KINDS = ['kafka', 'rabbit', 'stream', 'pubsub'];
const query = new URLSearchParams(location.search);
if (query.has('embed')) document.body.classList.add('embed');

let mode = KINDS.includes(query.get('view')) || query.get('view') === 'all' ? query.get('view') : 'kafka';
let consumers = 3, useKey = true, speed = 1, paused = false, auto = false;
let stages = [], clock = 0, plan = [], nextAuto = 0, order = 0, msgId = 0, seed = 7, scenario = null;

const FREE = '아래 버튼으로 직접 보내고 멈춰 보세요';
const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const sims = () => stages.map(s => s.sim);
const each = fn => sims().forEach(fn);
const later = (ms, fn) => plan.push({ at: clock + ms, fn });

// ── 따라 해 보기 ──
const many = (n, gap = 420) => { for (let i = 0; i < n; i++) later(i * gap, sendOrder); };
const SCENARIOS = {
  relay: {
    label: '파티션과 복제', ask: '어디에 저장될까?', view: 'kafka', n: 3, run: () => many(7, 1300),
    title: '메시지 하나가 저장되기까지', text: '주문 번호가 파티션을 정합니다. 리더에 먼저 적히고, 작은 상자로 나뉘어 다른 브로커 두 대로 복사됩니다. 복사가 끝나면 점선이 채워지고 컨슈머가 가져갑니다.',
    real: '실험에서도 주문 20건의 메시지 60개가 파티션 0, 1, 2에 21개, 15개, 24개로 나뉘었습니다. 키로 나누면 개수가 똑같지는 않습니다.',
  },
  order: {
    label: '순서', ask: '순서가 지켜질까?', metric: 'broken', view: 'all', n: 3, run: () => many(10),
    title: '접수, 결제, 배송의 순서가 지켜지는지 봅니다', text: '컨슈머 3개가 나눠 처리하고, 걸리는 시간은 메시지마다 다릅니다. 카프카는 같은 주문이 한 컨슈머로만 가므로 순서가 그대로입니다. RabbitMQ와 Redis Streams는 뒤 단계가 먼저 끝나기도 합니다.',
    real: '실험(컨슈머 6개, 주문 20건)에서 순서가 뒤집힌 주문: 카프카 0건, RabbitMQ 14건, Redis Streams 14건',
  },
  scale: {
    label: '컨슈머 늘리기', ask: '늘리면 빨라질까?', metric: 'done', view: 'all', n: 6, run: () => many(12, 250),
    title: '파티션 3개에 컨슈머 6개를 붙입니다', text: '카프카는 파티션 하나를 그룹 안의 컨슈머 하나만 맡으므로 셋은 할 일이 없습니다. RabbitMQ와 Redis Streams는 여섯이 모두 일합니다.',
    real: '실험(50ms짜리 120개)에서 컨슈머 3개 → 6개: 카프카 2.2초 → 2.2초, RabbitMQ 2.1초 → 1.0초, Redis Streams 2.0초 → 1.0초',
  },
  late: {
    label: '늦게 온 분석팀', ask: '늦게 와도 읽을까?', metric: 'analytics', view: 'all', n: 3, run: () => { many(4); later(9500, () => joinAnalytics()); later(16500, sendOrder); },
    title: '결제팀이 다 읽은 뒤에 분석팀이 접속합니다', text: '카프카와 Redis Streams에는 기록이 남아 있어 처음부터 읽습니다. RabbitMQ 큐에서는 이미 지워졌고, Pub/Sub은 저장한 적이 없어 새로 오는 메시지만 받습니다.',
    real: '실험에서 나중에 온 팀이 받은 메시지(100개 중): 카프카 100개, Redis Streams 100개, RabbitMQ 0개, Pub/Sub 0개',
  },
  crash: {
    label: '컨슈머 장애', ask: '컨슈머가 죽으면?', metric: 'done', view: 'all', n: 3, run: () => { many(7); later(3300, () => each(s => s.kill('C3'))); },
    title: 'C3이 일하는 도중에 강제로 종료됩니다', text: '처리하던 메시지가 언제 다른 컨슈머로 넘어가는지 보시면 됩니다. Redis Streams는 대기 목록에 남으므로 XAUTOCLAIM 버튼을 눌러 직접 넘겨야 합니다.',
    real: '실험(기본 설정)에서 다시 시작되기까지: RabbitMQ 0.15초, 카프카 46.3초, Redis Streams는 자동으로 넘어가지 않음',
  },
  broker: {
    label: '브로커 장애', ask: '서버가 죽으면?', view: 'kafka', n: 3, run: () => { many(12, 1100); later(4200, () => each(s => s.killBroker(3))); later(12500, () => each(s => s.reviveBroker(3))); },
    title: 'kafka3을 멈췄다가 되살립니다', text: 'kafka3이 리더이던 파티션은 새 리더가 뽑힐 때까지 멈추고, 프로듀서가 메시지를 들고 기다립니다. 복사본이 있으므로 저장된 메시지는 그대로입니다.',
    real: '실험에서 쓰기가 멈춘 시간: 강제 종료 10.0초, 정상 종료 0.2초. 두 경우 모두 1,000개가 빠짐없이 남음',
  },
};

// ── 화면 만들기 ──
function build() {
  $('stages').className = mode === 'all' ? 'many' : 'one';
  $('stages').innerHTML = '';
  stages = (mode === 'all' ? KINDS : [mode]).map(kind => {
    const el = document.createElement('section');
    el.className = 'st';
    el.innerHTML = `<div class="top"><div><h2>${TITLES[kind][0]}</h2><p>${TITLES[kind][1]}</p></div><div class="count"></div></div><svg role="img" aria-label="${TITLES[kind][0]}의 메시지 흐름"></svg><p class="say"></p>`;
    $('stages').append(el);
    const st = new Stage(el.querySelector('svg'), new Sim(kind, { consumers, useKey }));
    st.count = el.querySelector('.count');
    st.say = el.querySelector('.say');
    st.svg.addEventListener('pointerdown', e => {
      const hit = e.target.closest('[data-act]');
      if (!hit) return;
      const { act, id } = hit.dataset;
      if (act === 'kill') st.sim.kill(id);
      if (act === 'claim') st.sim.claim();
      if (act === 'broker-kill') st.sim.killBroker(+id);
      if (act === 'broker-up') st.sim.reviveBroker(+id);
      labels();
    });
    return st;
  });
  $('score').hidden = mode !== 'all';
  labels();
}

function restart({ keepScenario } = {}) {
  clock = 0; plan = []; nextAuto = 0; order = 0; msgId = 0; seed = 7;
  if (!keepScenario) { scenario = null; $('guide').hidden = true; $('ask').textContent = FREE; }
  build();
}

function labels() {
  document.querySelectorAll('#tabs button').forEach(b => {
    b.setAttribute('aria-pressed', b.dataset.k === mode);
    if (b.dataset.k === mode) $('tabs').scrollLeft = b.offsetLeft - 60;
  });
  document.querySelectorAll('#scen button').forEach(b => {
    b.setAttribute('aria-pressed', b.dataset.k === scenario);
    if (b.dataset.k === scenario) $('scen').scrollLeft = b.offsetLeft - 16;
  });
  $('cn').textContent = consumers;
  $('minus').disabled = consumers <= 1;
  $('kill').disabled = !sims().some(s => s.members.some(c => c.name === 'C1' && c.alive));
  $('plus').disabled = consumers >= 6;
  $('auto').setAttribute('aria-pressed', auto);
  $('key').setAttribute('aria-pressed', useKey);
  $('key').hidden = mode !== 'kafka' && mode !== 'all';
  $('pause').setAttribute('aria-pressed', paused);
  $('pause').textContent = paused ? '계속하기' : '일시정지';
}

function sendOrder() {
  order++;
  const ms = STEPS.map(() => 500 + random() * 1700);
  STEPS.forEach((_, step) => {
    const m = { id: msgId++, order, step, ms: ms[step] };
    later(step * 130, () => each(s => s.send({ ...m })));
  });
}
const joinAnalytics = () => each(s => s.join('ana'));

function startScenario(k) {
  const s = SCENARIOS[k];
  scenario = k; mode = s.view; consumers = s.n; useKey = true; auto = false; paused = false;
  restart({ keepScenario: true });
  $('guide').hidden = false;
  $('ask').textContent = s.title;
  $('guide').innerHTML = `<p>${s.text}</p><p class="real"><b>실제로 돌려 보니</b>${s.real.replace(/^실험(에서도 |에서 |)/, '')}</p>`;
  s.run();
}

// ── 버튼 ──
for (const [k, name] of [['kafka', '카프카'], ['rabbit', 'RabbitMQ'], ['stream', 'Redis Streams'], ['pubsub', 'Redis Pub/Sub'], ['all', '넷을 나란히']]) {
  const b = Object.assign(document.createElement('button'), { textContent: name, onclick: () => { mode = k; restart(); if (auto) return; many(2, 1500); } });
  b.dataset.k = k; $('tabs').append(b);
}
for (const [k, s] of Object.entries(SCENARIOS)) {
  const b = Object.assign(document.createElement('button'), { innerHTML: `<small>${s.label}</small>${s.ask}`, onclick: () => startScenario(k) });
  b.dataset.k = k; $('scen').append(b);
}
$('send').onclick = sendOrder;
$('auto').onclick = () => { auto = !auto; nextAuto = clock; labels(); };
$('plus').onclick = () => { if (consumers < 6) { consumers++; each(s => s.join('pay')); labels(); } };
$('minus').onclick = () => { if (consumers > 1) { consumers--; each(s => s.leave()); labels(); } };
$('kill').onclick = () => each(s => s.kill('C1'));
$('ana').onclick = joinAnalytics;
$('key').onclick = () => { useKey = !useKey; each(s => { s.useKey = useKey; }); labels(); };
$('pause').onclick = () => { paused = !paused; labels(); };
$('speed').onchange = e => { speed = +e.target.value; };
$('reset').onclick = () => (scenario ? startScenario(scenario) : restart());

// ── 매 프레임 ──
function advance(ms) {
  clock += ms;
  if (auto && clock >= nextAuto) { sendOrder(); nextAuto = clock + 2600; }
  const due = plan.filter(p => p.at <= clock).sort((a, b) => a.at - b.at);
  plan = plan.filter(p => p.at > clock);
  due.forEach(p => p.fn());
  each(s => s.step(ms));
}
function render() {
  const alive = stages[0].sim.members.filter(c => c.group === 'pay').length;
  if (alive !== consumers) { consumers = alive; labels(); }     // 죽은 컨슈머가 빠지면 숫자도 맞춤
  for (const st of stages) {
    st.draw();
    const s = st.sim.stats(), kind = st.sim.kind;
    const items = [['보냄', s.sent], ['처리', s.done], kind === 'pubsub' ? ['사라짐', s.lost, s.lost > 0] : ['뒤집힘', s.broken, s.broken > 0]];
    if (st.sim.members.some(c => c.group === 'ana')) items.push(['분석팀 읽음', s.analytics]);
    const html = items.map(([k, v, bad]) => `<span><b class="${bad ? 'bad' : ''}">${v}</b>${k}</span>`).join('');
    if (st.countHtml !== html) st.count.innerHTML = st.countHtml = html;
    const say = st.sim.log[0]?.text ?? '';
    if (st.sayText !== say) st.say.textContent = st.sayText = say;
  }
  if (mode === 'all') score();
}
// 휴대폰에서는 넷이 한 화면에 안 들어오므로, 비교할 숫자를 위에 모아 둡니다. 누르면 그 시스템으로 이동합니다
const METRIC = { broken: '순서가 뒤집힌 주문', done: '처리한 메시지', analytics: '분석팀이 읽은 메시지' };
let scoreHtml = '';
function score() {
  const key = SCENARIOS[scenario]?.metric ?? 'done';
  const html = `<p>${METRIC[key]}</p>` + stages.map((s, i) => `<button data-i="${i}"><b class="${key === 'broken' && s.sim.stats().broken ? 'bad' : ''}">${s.sim.stats()[key]}</b>${TITLES[s.sim.kind][0].replace('Redis ', '')}</button>`).join('');
  if (html !== scoreHtml) $('score').innerHTML = scoreHtml = html;
}
$('score').addEventListener('pointerup', e => {
  const b = e.target.closest('button');
  if (b) $('stages').scrollTo({ left: $('stages').children[b.dataset.i].offsetLeft - 16, behavior: 'smooth' });
});
let last = 0;
function frame(now) {
  const dt = Math.min(50, now - last) * speed;
  last = now;
  if (!paused) for (let left = dt; left > 0; left -= 16) advance(Math.min(16, left));
  render();
  requestAnimationFrame(frame);
}

if (SCENARIOS[query.get('play')]) startScenario(query.get('play'));
else {
  $('ask').textContent = FREE;
  build();
  if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {   // 움직임 줄이기를 켠 사람에게는 자동 재생하지 않음
    if (mode === 'kafka') startScenario('relay'); else many(6, 900);
  }
}
requestAnimationFrame(frame);
