// 外資操作異常股：漲停且外資賣超、跌停且外資買超
(function () {
  const $ = (id) => document.getElementById(id);
  const fmt = (n, d = 2) => n == null ? '—' : n.toLocaleString('zh-TW', { minimumFractionDigits: d, maximumFractionDigits: d });
  const sg = (v, d = 0) => v == null ? '—' : `<span class="${v > 0 ? 'up' : v < 0 ? 'down' : ''}">${v > 0 ? '+' : ''}${fmt(v, d)}</span>`;
  let J = null, typ = '';
  const wk = (d) => '日一二三四五六'[new Date(d + 'T00:00:00+08:00').getDay()];

  function render() {
    const d = $('fa-date').value;
    // 當日成交量 > 1,000 張且 |外資買賣超 ÷ 成交量| > 5%
    const all = (J.days[d] || []).filter((r) => r.vol > 1000 && Math.abs(r.flots) / r.vol > 0.05);
    const rows = all.filter((r) => !typ || (typ === 'up') === r.up);
    const nu = all.filter((r) => r.up).length;
    $('fa-status').textContent = `漲停外資賣超 ${nu} 檔 · 跌停外資買超 ${all.length - nu} 檔`;
    $('fa-body').innerHTML = rows.map((r) => `<tr>
      <td><span class="${r.up ? 'up' : 'down'}">${r.type}</span></td>
      <td>${r.name}<span class="code">${r.code}${r.mkt === '上櫃' ? '櫃' : ''}</span></td>
      <td class="r">${fmt(r.close)}</td><td class="r">${sg(r.chg, 2)}%</td>
      <td class="r">${sg(r.flots)}</td><td class="r hide-sm">${sg(r.tlots)}</td>
      <td class="r hide-sm">${r.vol == null ? '—' : r.vol.toLocaleString('zh-TW')}</td><td class="r hide-sm">${fmt(Math.abs(r.flots) / r.vol * 100, 1)}%</td>
      <td class="r"><b>${sg(r.famt, 2)}</b></td></tr>`).join('')
      || '<tr><td colspan="9" class="muted">這天沒有符合條件的個股</td></tr>';
  }

  let started = false;
  async function init() {
    if (started) return;
    started = true;
    try { J = await (await fetch('data/inst_anom.json', { cache: 'no-cache' })).json(); } catch (e) { $('fa-status').textContent = '尚無資料'; return; }
    const ds = Object.keys(J.days).sort().reverse();
    $('fa-date').innerHTML = ds.map((d) => `<option value="${d}">${d}（${wk(d)}）</option>`).join('');
    $('fa-date').addEventListener('change', render);
    $('fa-type').querySelectorAll('button').forEach((b) => b.addEventListener('click', () => {
      $('fa-type').querySelectorAll('button').forEach((x) => x.classList.toggle('on', x === b));
      typ = b.dataset.t; render();
    }));
    render();
  }
  document.querySelectorAll('.tab').forEach((t) => t.addEventListener('click', () => { if (t.dataset.tab === 'fanom') init(); }));
})();
