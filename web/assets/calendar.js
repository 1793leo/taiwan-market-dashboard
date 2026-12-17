// 行事曆：子頁籤「財經事件」（assets/events.json，手動維護）與「法說會」（data/calls.json，每天 06:07 爬 Yahoo）
(function () {
  const $ = (id) => document.getElementById(id);
  const WK = '日一二三四五六';
  const today = new Date(Date.now() + 8 * 3600e3).toISOString().slice(0, 10);
  const dt = (s) => new Date(s + 'T00:00:00Z');
  const diff = (a, b) => Math.round((dt(a) - dt(b)) / 864e5);
  const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const rel = (d) => { const n = diff(d, today); return n === 0 ? '今天' : n === 1 ? '明天' : n === -1 ? '昨天' : n > 0 ? `${n} 天後` : `${-n} 天前`; };
  const label = (d) => { const x = dt(d); return `${x.getUTCMonth() + 1} 月 ${x.getUTCDate()} 日（${WK[x.getUTCDay()]}）`; };

  function view(k, load) {
    let E = [], TAGS = {}, sel = today, ym = today.slice(0, 7);
    const color = (t) => TAGS[t] || '#6b7078';
    const on = (d) => E.filter((e) => e.date === d).sort((a, b) => (a.time || '').localeCompare(b.time || '') || (a.title || '').localeCompare(b.title || ''));
    function cal() {
      const [y, m] = ym.split('-').map(Number);
      $(k + '-title').textContent = `${y} 年 ${m} 月`;
      const first = new Date(Date.UTC(y, m - 1, 1)), n = new Date(Date.UTC(y, m, 0)).getUTCDate();
      let h = '<span></span>'.repeat(first.getUTCDay());
      for (let i = 1; i <= n; i++) {
        const d = `${ym}-${String(i).padStart(2, '0')}`, ev = on(d), w = (first.getUTCDay() + i - 1) % 7;
        const cls = ['cal-day', ev.length ? 'has' : '', d === today ? 'today' : '', d === sel ? 'sel' : '', w === 0 || w === 6 ? 'off' : ''].join(' ');
        h += `<button class="${cls}" data-d="${d}"><b>${i}</b></button>`;
      }
      $(k + '-days').innerHTML = h;
      $(k + '-days').querySelectorAll('button').forEach((b) => b.addEventListener('click', () => pick(b.dataset.d)));
    }
    const item = (e) => `<div class="ev-item"><div class="ev-time">${esc(e.time || '全天')}</div><div>
        <div class="ev-title">${e.tag ? `<span class="ev-tag" style="--c:${color(e.tag)}">${esc(e.tag)}</span>` : ''}${esc(e.title)}</div>
        ${e.note ? `<div class="ev-note">${esc(e.note)}</div>` : ''}</div></div>`;
    function day() {
      const ev = on(sel);
      $(k + '-sel').textContent = label(sel);
      $(k + '-rel').textContent = rel(sel);
      $(k + '-cnt').textContent = ev.length ? `· ${ev.length} 筆` : '';
      $(k + '-list').innerHTML = ev.length ? ev.map(item).join('') : '<div class="ev-empty">這一天沒有事件</div>';
    }
    function pick(d) { sel = d; ym = d.slice(0, 7); cal(); day(); }
    function shift(n) {
      let [y, m] = ym.split('-').map(Number); m += n;
      if (m < 1) { m = 12; y--; } if (m > 12) { m = 1; y++; }
      ym = `${y}-${String(m).padStart(2, '0')}`; cal();
    }
    let started = false;
    return async function init() {
      if (started) return;
      started = true;
      ({ E, TAGS } = await load());
      $(k + '-legend').innerHTML = Object.keys(TAGS).length > 1 ? Object.keys(TAGS).map((t) => `<span style="--c:${TAGS[t]}">${esc(t)}</span>`).join('') : '';
      $(k + '-prev').addEventListener('click', () => shift(-1));
      $(k + '-next').addEventListener('click', () => shift(1));
      $(k + '-today').addEventListener('click', () => pick(today));
      pick(today);
    };
  }

  const initEv = view('ev', async () => {
    try { const j = await (await fetch('assets/events.json', { cache: 'no-cache' })).json(); return { E: j.events || [], TAGS: j.tags || {} }; } catch (e) { return { E: [], TAGS: {} }; }
  });
  const initCall = view('call', async () => {
    try {
      const c = await (await fetch('data/calls.json', { cache: 'no-cache' })).json();
      return { TAGS: {}, E: c.map((x) => ({ date: x.date, time: x.time, title: `${x.name}（${x.code}）`, tag: x.industry || '',
        note: [x.info, x.place].filter(Boolean).join(' · ') })) };
    } catch (e) { return { E: [], TAGS: {} }; }
  });
  document.querySelectorAll('.tab').forEach((t) => t.addEventListener('click', () => {
    if (t.dataset.tab === 'cal-ev') initEv();
    if (t.dataset.tab === 'cal-call') initCall();
  }));
})();
