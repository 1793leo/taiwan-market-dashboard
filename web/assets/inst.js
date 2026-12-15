// 法人買賣超：外資／投信近一日個股買賣超，依金額排序
(function () {
  const $ = (id) => document.getElementById(id);
  const fmt = (n, d = 2) => n == null ? '—' : n.toLocaleString('zh-TW', { minimumFractionDigits: d, maximumFractionDigits: d });
  const pct = (v) => v == null ? '—' : `<span class="${v > 0 ? 'up' : v < 0 ? 'down' : ''}">${v > 0 ? '+' : ''}${fmt(v)}%</span>`;
  let J = null, who = 'foreign', mk = '';
  const NAME = { foreign: '外資', trust: '投信' };

  const body = (rows) => rows.map((r, i) => `<tr>
      <td class="muted">${i + 1}</td><td>${r.name}<span class="code">${r.code}${r.mkt === '上櫃' ? '櫃' : ''}</span></td>
      <td class="r"><b>${fmt(Math.abs(r.amt))}</b></td><td class="r">${Math.abs(r.lots).toLocaleString('zh-TW')}</td>
      <td class="r hide-sm">${r.pv == null ? '—' : fmt(r.pv, 1) + '%'}</td><td class="r">${fmt(r.close)}</td><td class="r">${pct(r.chg)}</td></tr>`).join('')
    || '<tr><td colspan="7" class="muted">沒有資料</td></tr>';

  function render() {
    const d = J[who], f = (rows) => rows.filter((r) => !mk || r.mkt === mk);
    const b = f(d.buy), s = f(d.sell);
    $('in2-bbody').innerHTML = body(b);
    $('in2-sbody').innerHTML = body(s);
    const sb = b.reduce((a, r) => a + r.amt, 0), ss = s.reduce((a, r) => a + r.amt, 0), net = sb + ss;
    $('in2-k1').textContent = `${NAME[who]}買超合計`;
    $('in2-k2').textContent = `${NAME[who]}賣超合計`;
    $('in2-buy').textContent = fmt(sb);
    $('in2-buyd').textContent = `${b.length} 檔 · 億元`;
    $('in2-sell').textContent = fmt(Math.abs(ss));
    $('in2-selld').textContent = `${s.length} 檔 · 億元`;
    $('in2-net').innerHTML = `<span class="${net > 0 ? 'up' : net < 0 ? 'down' : ''}">${net > 0 ? '+' : ''}${fmt(net)}</span>`;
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
    const wk = '日一二三四五六'[new Date(J.date + 'T00:00:00+08:00').getDay()];
    $('in2-date').textContent = `${J.date}（${wk}）${J.markets.length < 2 ? ' · 僅' + (J.markets[0] === 'twse' ? '上市' : '上櫃') : ''}`;
    render();
  }
  document.querySelectorAll('.tab').forEach((t) => t.addEventListener('click', () => { if (t.dataset.tab === 'inst') init(); }));
})();
