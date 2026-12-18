// RS強勢：IBD／Minervini 式 RS Rating > 90、20 日均量 > 1,000 張
(function () {
  const $ = (id) => document.getElementById(id);
  const fmt = (n, d = 2) => n == null ? '—' : n.toLocaleString('zh-TW', { minimumFractionDigits: d, maximumFractionDigits: d });
  const sg = (v, d = 1) => v == null ? '—' : `<span class="${v > 0 ? 'up' : v < 0 ? 'down' : ''}">${v > 0 ? '+' : ''}${fmt(v, d)}%</span>`;
  let J = null, mk = '';
  function render() {
    const rows = J.rows.filter((r) => !mk || r.mkt === mk);
    $('rs-body').innerHTML = rows.map((r, i) => `<tr>
      <td class="muted">${i + 1}</td><td>${r.code} ${r.name}${r.mkt === '上櫃' ? '<span class="code">櫃</span>' : ''}</td>
      <td class="r">${fmt(r.close)}</td><td class="r">${sg(r.chg, 2)}</td><td class="r hide-sm">${r.avg20.toLocaleString('zh-TW')}</td>
      <td class="r">${sg(r.r3)}</td><td class="r hide-sm">${sg(r.r6)}</td><td class="r">${sg(r.r12)}</td>
      <td class="r"><b>${r.rs}</b></td></tr>`).join('')
      || '<tr><td colspan="9" class="muted">沒有符合條件的個股</td></tr>';
    $('rs-status').textContent = `${J.date} · 母體 ${J.universe.toLocaleString('zh-TW')} 檔 · 符合 ${rows.length} 檔`;
  }
  let started = false;
  async function init() {
    if (started) return;
    started = true;
    try { J = await (await fetch('data/rs.json', { cache: 'no-cache' })).json(); } catch (e) { $('rs-status').textContent = '尚無資料'; return; }
    $('rs-mk').querySelectorAll('button').forEach((b) => b.addEventListener('click', () => {
      $('rs-mk').querySelectorAll('button').forEach((x) => x.classList.toggle('on', x === b));
      mk = b.dataset.m; render();
    }));
    render();
  }
  document.querySelectorAll('.tab').forEach((t) => t.addEventListener('click', () => { if (t.dataset.tab === 'rs') init(); }));
})();
