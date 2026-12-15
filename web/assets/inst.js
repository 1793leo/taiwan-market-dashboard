// 法人買賣超：外資／投信近一日個股買賣超，依金額排序
(function () {
  const $ = (id) => document.getElementById(id);
  const fmt = (n, d = 2) => n == null ? '—' : n.toLocaleString('zh-TW', { minimumFractionDigits: d, maximumFractionDigits: d });
  const pct = (v) => v == null ? '—' : `<span class="${v > 0 ? 'up' : v < 0 ? 'down' : ''}">${v > 0 ? '+' : ''}${fmt(v)}%</span>`;
  let J = null, who = 'foreign', mk = '', BOTH = new Set();
  const NAME = { foreign: '外資', trust: '投信' };

  const body = (rows) => rows.map((r, i) => `<tr>
      <td class="muted">${i + 1}</td><td>${BOTH.has(r.mkt + r.code) ? '<span class="in2-star" title="外資、投信同買">★</span>' : ''}${r.name}<span class="code">${r.code}${r.mkt === '上櫃' ? '櫃' : ''}</span></td>
      <td class="r">${r.lots.toLocaleString('zh-TW')}</td><td class="r">${fmt(r.close)}</td><td class="r">${pct(r.chg)}</td>
      <td class="r"><b class="${r.amt > 0 ? 'up' : 'down'}">${r.amt > 0 ? '+' : ''}${fmt(r.amt)}</b></td></tr>`).join('')
    || '<tr><td colspan="6" class="muted">沒有資料</td></tr>';

  function render() {
    const d = J[who], f = (rows) => rows.filter((r) => !mk || r.mkt === mk);
    const b = f(d.buy), s = f(d.sell);
    $('in2-bbody').innerHTML = body(b);
    $('in2-sbody').innerHTML = body(s);
  }

  const seg = (id, attr, set) => $(id).querySelectorAll('button').forEach((b) => b.addEventListener('click', () => {
    $(id).querySelectorAll('button').forEach((x) => x.classList.toggle('on', x === b));
    set(b.dataset[attr]); if (J) render();
  }));

  let started = false;
  async function init() {
    if (started) return;
    started = true;
    seg('in2-sub', 's', (v) => { who = v; });
    seg('in2-mk', 'm', (v) => { mk = v; });
    try { J = await (await fetch('data/inst.json', { cache: 'no-cache' })).json(); } catch (e) { $('in2-date').textContent = '尚無資料'; return; }
    const tb = new Set(J.trust.buy.map((r) => r.mkt + r.code));
    BOTH = new Set(J.foreign.buy.map((r) => r.mkt + r.code).filter((k) => tb.has(k)));
    const wk = '日一二三四五六'[new Date(J.date + 'T00:00:00+08:00').getDay()];
    $('in2-date').textContent = `${J.date}（${wk}）${J.markets.length < 2 ? ' · 僅' + (J.markets[0] === 'twse' ? '上市' : '上櫃') : ''}`;
    render();
  }
  document.querySelectorAll('.tab').forEach((t) => t.addEventListener('click', () => { if (t.dataset.tab === 'inst') init(); }));
})();
