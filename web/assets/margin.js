// 融資鎖碼股：近 10 日融資增加 ÷ 淨成交量（成交量 − 當沖量）＞ 10%
(function () {
  const $ = (id) => document.getElementById(id);
  const fmt = (n, d = 2) => n == null ? '—' : n.toLocaleString('zh-TW', { minimumFractionDigits: d, maximumFractionDigits: d });
  const sg = (v) => v == null ? '—' : `<span class="${v > 0 ? 'up' : v < 0 ? 'down' : ''}">${v > 0 ? '+' : ''}${fmt(v)}%</span>`;
  let J = null, mk = '';
  function render() {
    const rows = J.rows.filter((r) => !mk || r.mkt === mk);
    $('mg-body').innerHTML = rows.map((r, i) => `<tr>
      <td class="muted">${i + 1}</td><td>${r.name}<span class="code">${r.code}${r.mkt === '上櫃' ? '櫃' : ''}</span></td>
      <td class="r">${fmt(r.close)}</td><td class="r">${sg(r.ret)}</td>
      <td class="r">${r.inc.toLocaleString('zh-TW')}</td><td class="r">${r.net.toLocaleString('zh-TW')}</td><td class="r hide-sm">${r.avg.toLocaleString('zh-TW')}</td>
      <td class="r hide-sm">${r.dtp == null ? '—' : fmt(r.dtp, 1) + '%'}</td><td class="r hide-sm">${r.bal.toLocaleString('zh-TW')}</td>
      <td class="r"><b>${fmt(r.ratio)}%</b></td></tr>`).join('')
      || '<tr><td colspan="10" class="muted">沒有符合條件的個股</td></tr>';
    $('mg-status').textContent = `${J.from} ~ ${J.to} · ${rows.length} 檔`;
  }
  let started = false;
  async function init() {
    if (started) return;
    started = true;
    try { J = await (await fetch('data/margin.json', { cache: 'no-cache' })).json(); } catch (e) { $('mg-status').textContent = '尚無資料'; return; }
    $('mg-mk').querySelectorAll('button').forEach((b) => b.addEventListener('click', () => {
      $('mg-mk').querySelectorAll('button').forEach((x) => x.classList.toggle('on', x === b));
      mk = b.dataset.m; render();
    }));
    render();
  }
  document.querySelectorAll('.tab').forEach((t) => t.addEventListener('click', () => { if (t.dataset.tab === 'margin') init(); }));
})();
