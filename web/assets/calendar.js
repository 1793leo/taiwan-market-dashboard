// 行事曆：小日曆點選日期，右側顯示當日事件與 30 天內即將到來的事件（資料：assets/events.json）
(function () {
  const $ = (id) => document.getElementById(id);
  const WK = '日一二三四五六';
  const iso = (d) => d.toISOString().slice(0, 10);
  const today = iso(new Date(Date.now() + 8 * 3600e3));
  const dt = (s) => new Date(s + 'T00:00:00Z');
  const diff = (a, b) => Math.round((dt(a) - dt(b)) / 864e5);
  const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  let E = [], TAGS = {}, sel = today, ym = today.slice(0, 7);
  const color = (t) => TAGS[t] || TAGS['其他'] || '#7c6c5c';
  const on = (d) => E.filter((e) => e.date === d).sort((a, b) => (a.time || '').localeCompare(b.time || ''));
  const rel = (d) => { const n = diff(d, today); return n === 0 ? '今天' : n === 1 ? '明天' : n === -1 ? '昨天' : n > 0 ? `${n} 天後` : `${-n} 天前`; };
  const label = (d) => { const x = dt(d); return `${x.getUTCMonth() + 1} 月 ${x.getUTCDate()} 日（${WK[x.getUTCDay()]}）`; };

  function cal() {
    const [y, m] = ym.split('-').map(Number);
    $('ev-title').textContent = `${y} 年 ${m} 月`;
    const first = new Date(Date.UTC(y, m - 1, 1)), n = new Date(Date.UTC(y, m, 0)).getUTCDate();
    let h = '<span></span>'.repeat(first.getUTCDay());
    for (let i = 1; i <= n; i++) {
      const d = `${ym}-${String(i).padStart(2, '0')}`, ev = on(d), w = (first.getUTCDay() + i - 1) % 7;
      const cls = ['cal-day', ev.length ? 'has' : '', d === today ? 'today' : '', d === sel ? 'sel' : '', w === 0 || w === 6 ? 'off' : ''].join(' ');
      const dots = [...new Set(ev.map((e) => e.tag))].slice(0, 4).map((t) => `<s style="--c:${color(t)}"></s>`).join('');
      h += `<button class="${cls}" data-d="${d}" title="${ev.map((e) => esc(e.title)).join('\n')}"><b>${i}</b><span class="dots">${dots}</span></button>`;
    }
    $('ev-days').innerHTML = h;
    $('ev-days').querySelectorAll('button').forEach((b) => b.addEventListener('click', () => pick(b.dataset.d)));
  }

  const item = (e) => `<div class="ev-item"><div class="ev-time">${esc(e.time || '全天')}</div><div>
      <div class="ev-title"><span class="ev-tag" style="--c:${color(e.tag)}">${esc(e.tag || '其他')}</span>${esc(e.title)}</div>
      ${e.note ? `<div class="ev-note">${esc(e.note)}</div>` : ''}</div></div>`;

  function day() {
    $('ev-sel').textContent = label(sel);
    $('ev-rel').textContent = rel(sel);
    const ev = on(sel);
    $('ev-list').innerHTML = ev.length ? ev.map(item).join('') : '<div class="ev-empty">這一天沒有事件</div>';
  }

  function upcoming() {
    const ds = [...new Set(E.map((e) => e.date))].filter((d) => { const n = diff(d, today); return n >= 0 && n <= 30; }).sort();
    $('ev-upcoming').innerHTML = ds.map((d) => `<div class="ev-grp" data-d="${d}">
        <div class="ev-gd"><b>${d.slice(5).replace('-', '/')}（${WK[dt(d).getUTCDay()]}）</b><span>${rel(d)}</span></div>
        <div class="ev-gl">${on(d).map((e) => `<div><span class="ev-tag" style="--c:${color(e.tag)}">${esc(e.tag || '其他')}</span>${e.time ? `<span class="muted">${esc(e.time)}</span> ` : ''}${esc(e.title)}</div>`).join('')}</div>
      </div>`).join('') || '<div class="ev-empty">30 天內沒有事件</div>';
    $('ev-upcoming').querySelectorAll('.ev-grp').forEach((g) => g.addEventListener('click', () => pick(g.dataset.d)));
  }

  function pick(d) { sel = d; ym = d.slice(0, 7); cal(); day(); }
  function shift(k) {
    let [y, m] = ym.split('-').map(Number); m += k;
    if (m < 1) { m = 12; y--; } if (m > 12) { m = 1; y++; }
    ym = `${y}-${String(m).padStart(2, '0')}`; cal();
  }

  let started = false;
  async function init() {
    if (started) return;
    started = true;
    try { const j = await (await fetch('assets/events.json', { cache: 'no-cache' })).json(); E = j.events || []; TAGS = j.tags || {}; } catch (e) { E = []; }
    $('ev-legend').innerHTML = Object.keys(TAGS).map((t) => `<span style="--c:${TAGS[t]}">${esc(t)}</span>`).join('');
    $('ev-prev').addEventListener('click', () => shift(-1));
    $('ev-next').addEventListener('click', () => shift(1));
    $('ev-today').addEventListener('click', () => pick(today));
    pick(today); upcoming();
  }
  document.querySelectorAll('.tab').forEach((t) => t.addEventListener('click', () => { if (t.dataset.tab === 'cal') init(); }));
})();
