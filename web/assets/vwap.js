// 均價之上：今日收盤價 > 當日均價、成交量 > 1,000 張，附近三月營收年增率
(function () {
  const $ = (id) => document.getElementById(id);
  const fmt = (n, d = 2) => n == null ? '—' : n.toLocaleString('zh-TW', { minimumFractionDigits: d, maximumFractionDigits: d });
  const pct = (v) => v == null ? '<span class="muted">—</span>' : `<span class="${v > 0 ? 'up' : v < 0 ? 'down' : ''}">${v > 0 ? '+' : ''}${fmt(v)}%</span>`;
  let J = null, sortKey = 'amt', dir = -1;
  const COLS = [
    ['code', '代號'], ['name', '名稱'], ['mkt', '市場'], ['close', '收盤價', 1], ['chg', '漲跌幅', 1], ['vwap', '均價', 1],
    ['gap', '距均價', 1], ['lots', '成交量(張)', 1], ['amt', '成交值(億)', 1],
  ];
  const ym = (m) => `${+m.slice(5)}月營收年增`;

  function head() {
    const cols = [...COLS, ...J.months.map((m, i) => [`y${i}`, ym(m), 1])];
    $('vw-head').innerHTML = cols.map(([k, t, r]) =>
      `<th data-k="${k}" class="${r ? 'r' : ''} ${k === sortKey ? 'on' : ''}" data-dir="${dir < 0 ? '▼' : '▲'}">${t}</th>`).join('');
    $('vw-head').querySelectorAll('th').forEach((th) => th.addEventListener('click', () => {
      const k = th.dataset.k;
      dir = k === sortKey ? -dir : (['code', 'name', 'mkt'].includes(k) ? 1 : -1);
      sortKey = k; render();
    }));
  }

  function render() {
    const q = $('vw-q').value.trim(), mk = $('vw-mk').value, pos = $('vw-pos').checked;
    const val = (r, k) => k[0] === 'y' && k.length === 2 ? r.yoy[+k[1]] : r[k];
    let rows = J.rows.filter((r) => (!mk || r.mkt === mk) && (!q || r.code.includes(q) || r.name.includes(q))
      && (!pos || (r.yoy.length === 3 && r.yoy.every((v) => v != null && v > 0))));
    rows.sort((a, b) => {
      const x = val(a, sortKey), y = val(b, sortKey);
      if (x == null) return 1; if (y == null) return -1;
      return (typeof x === 'string' ? x.localeCompare(y) : x - y) * dir;
    });
    head();
    $('vw-body').innerHTML = rows.map((r) => `<tr>
      <td>${r.code}</td><td>${r.name}</td><td class="muted">${r.mkt}</td>
      <td class="r">${fmt(r.close)}</td><td class="r">${pct(r.chg)}</td><td class="r">${fmt(r.vwap)}</td>
      <td class="r">${pct(r.gap)}</td><td class="r">${r.lots.toLocaleString('zh-TW')}</td><td class="r">${fmt(r.amt)}</td>
      ${J.months.map((_, i) => `<td class="r">${pct(r.yoy[i])}</td>`).join('')}</tr>`).join('')
      || `<tr><td colspan="${COLS.length + J.months.length}" class="muted">沒有符合條件的個股</td></tr>`;
    const all = J.rows, up = all.filter((r) => r.chg > 0).length, dn = all.filter((r) => r.chg < 0).length;
    const g3 = all.filter((r) => r.yoy.length === 3 && r.yoy.every((v) => v != null && v > 0)).length;
    $('vw-n').textContent = rows.length === all.length ? all.length : `${rows.length} / ${all.length}`;
    $('vw-nd').textContent = `${J.date} 收盤`;
    $('vw-ud').innerHTML = `<span class="up">${up}</span> / <span class="down">${dn}</span>`;
    $('vw-amt').textContent = fmt(all.reduce((s, r) => s + r.amt, 0), 0);
    $('vw-g3').textContent = g3;
    $('vw-g3d').textContent = J.months.length ? `${J.months.map((m) => +m.slice(5)).join('、')} 月皆年增` : '營收資料尚未就緒';
  }

  let started = false;
  async function init() {
    if (started) return;
    started = true;
    try { J = await (await fetch('data/vwap.json', { cache: 'no-cache' })).json(); } catch (e) { $('vw-status').textContent = '尚無資料'; return; }
    $('vw-status').textContent = `${J.date} 盤後`;
    ['vw-q', 'vw-mk', 'vw-pos'].forEach((id) => $(id).addEventListener('input', render));
    render();
  }
  document.querySelectorAll('.tab').forEach((t) => t.addEventListener('click', () => { if (t.dataset.tab === 'vwap') init(); }));
})();
