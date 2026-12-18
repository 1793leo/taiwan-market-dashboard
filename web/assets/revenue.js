// 營收好：最近一個月營收年增 > 50%、成交量 > 1,000 張
(function () {
  const $ = (id) => document.getElementById(id);
  const fmt = (n, d = 2) => n == null ? '—' : n.toLocaleString('zh-TW', { minimumFractionDigits: d, maximumFractionDigits: d });
  const sg = (v) => v == null ? '<span class="muted">—</span>' : `<span class="${v > 0 ? 'up' : v < 0 ? 'down' : ''}">${v > 0 ? '+' : ''}${fmt(v)}%</span>`;
  let J = null, mk = '';
  function render() {
    const rows = J.rows.filter((r) => !mk || r.mkt === mk);
    $('rv-body').innerHTML = rows.map((r, i) => `<tr>
      <td class="muted">${i + 1}</td><td>${r.code} ${r.name}${r.mkt === '上櫃' ? '<span class="code">櫃</span>' : ''}</td>
      <td class="r">${fmt(r.close)}</td><td class="r">${sg(r.chg)}</td><td class="r">${r.lots.toLocaleString('zh-TW')}</td>
      <td class="r hide-sm">${fmt(r.rev)}</td><td class="r hide-sm">${sg(r.pyoy)}</td><td class="r"><b>${sg(r.yoy)}</b></td></tr>`).join('')
      || '<tr><td colspan="8" class="muted">沒有符合條件的個股</td></tr>';
    $('rv-status').textContent = `${+J.month.slice(5)} 月營收 · ${J.date} 成交量 · ${rows.length} 檔`;
  }
  let started = false;
  async function init() {
    if (started) return;
    started = true;
    try { J = await (await fetch('data/revenue.json', { cache: 'no-cache' })).json(); } catch (e) { $('rv-status').textContent = '尚無資料'; return; }
    const m = +J.month.slice(5);
    $('rv-hrev').textContent = `${m}月營收(億)`;
    $('rv-hp').textContent = `${m === 1 ? 12 : m - 1}月年增`;
    $('rv-hy').textContent = `${m}月營收年增`;
    $('rv-mk').querySelectorAll('button').forEach((b) => b.addEventListener('click', () => {
      $('rv-mk').querySelectorAll('button').forEach((x) => x.classList.toggle('on', x === b));
      mk = b.dataset.m; render();
    }));
    render();
  }
  document.querySelectorAll('.tab').forEach((t) => t.addEventListener('click', () => { if (t.dataset.tab === 'rev') init(); }));
})();
