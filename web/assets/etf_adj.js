// ETF 調整日相關：各 ETF 標的指數的資料截止日、審核基準日、生效日
(function () {
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
  const wk = (d) => '日一二三四五六'[new Date(d + 'T00:00:00+08:00').getDay()];
  let doc = null, filter = 'index', loaded = false;

  const fd = (d) => {
    if (!d) return '<span class="muted">—</span>';
    const est = doc && d > doc.cal_last;
    const past = doc && d < doc.today;
    return `<span class="ej-d${past ? ' past' : ''}${d === doc.today ? ' today' : ''}">${d.slice(2).replace(/-/g, '/')}（${wk(d)}）${est ? '<sup class="ej-est">估</sup>' : ''}</span>`;
  };
  const days = (d) => Math.round((new Date(d + 'T00:00:00') - new Date(doc.today + 'T00:00:00')) / 864e5);

  function render() {
    const q = $('ej-q').value.trim().toLowerCase();
    let rows = doc.rows;
    if (filter === 'index') rows = rows.filter((r) => r.kind === 'index');
    if (filter === 'soon') rows = rows.filter((r) => r.next && [r.next.cutoff, r.next.base, r.next.eff].some((d) => d && days(d) >= 0 && days(d) <= 60));
    if (q) rows = rows.filter((r) => r.code.toLowerCase().includes(q) || r.name.toLowerCase().includes(q));
    const order = { index: 0, futures: 1, active: 2, unknown: 3 };
    rows = [...rows].sort((a, b) => (order[a.kind] - order[b.kind]) || ((a.next?.eff || '9') < (b.next?.eff || '9') ? -1 : (a.next?.eff || '9') > (b.next?.eff || '9') ? 1 : 0));
    $('ej-body').innerHTML = rows.map((r) => {
      const head = `<td><b>${r.code}</b> <span class="muted">${esc(r.name)}</span></td>`;
      if (r.kind !== 'index') return `<tr class="ej-row dim">${head}<td class="hide-sm muted">${esc(r.index || '—')}</td><td colspan="5" class="muted">${esc(r.note)}</td></tr>`;
      const cell = (rule, k) => `<td><div class="ej-rule">${esc(rule)}</div><div class="ej-dates">${fd(r.last && r.last[k])} <span class="muted">→</span> <b>${fd(r.next && r.next[k])}</b></div></td>`;
      const soon = r.next && days(r.next.eff) >= 0 && days(r.next.eff) <= 30;
      return `<tr class="ej-row${soon ? ' soon' : ''}">${head}
        <td class="hide-sm"><div>${esc(r.index)}</div><div class="muted ej-rule">${esc(r.src)}</div></td>
        <td class="mono">${(r.months || []).join('、') || '—'} 月${r.next ? `<div class="ej-rule">下次 ${r.next.ym.slice(0, 4)}/${+r.next.ym.slice(5)}</div>` : ''}</td>
        ${cell(r.cutoff, 'cutoff')}${cell(r.base, 'base')}${cell(r.eff, 'eff')}
        <td class="r hide-sm">${r.trans ? r.trans + ' 日' : '—'}</td></tr>${r.extra ? `<tr class="ej-extra"><td></td><td colspan="6" class="muted">${esc(r.extra)}</td></tr>` : ''}`;
    }).join('') || '<tr><td colspan="7" class="none">沒有符合的 ETF</td></tr>';
  }

  function renderUpcoming() {
    const by = {};
    doc.upcoming.forEach((u) => { (by[u.date] = by[u.date] || []).push(u); });
    $('ej-up').innerHTML = Object.keys(by).sort().map((d) => `<div class="ej-day${d === doc.today ? ' today' : ''}">
      <div class="ej-dd"><b>${d.slice(5).replace('-', '/')}</b>（${wk(d)}）${d > doc.cal_last ? '<sup class="ej-est">估</sup>' : ''}<span class="muted">${days(d) === 0 ? '今天' : days(d) + ' 天後'}</span></div>
      ${by[d].map((u) => `<span class="ej-ev ${u.what === '生效日' ? 'eff' : u.what === '審核基準日' ? 'base' : 'cut'}">${u.code} ${esc(u.name)} · ${u.what}</span>`).join('')}</div>`).join('') || '<p class="muted">120 天內沒有排定的審核事件</p>';
  }

  async function init() {
    if (loaded) return;
    loaded = true;
    try {
      doc = await (await fetch('data/etf/adjust.json', { cache: 'no-cache' })).json();
    } catch (e) {
      $('ej-body').innerHTML = '<tr><td colspan="7" class="none">尚無資料</td></tr>';
      return;
    }
    $('ej-note').textContent = `計算日 ${doc.today} · 交易日曆至 ${doc.cal_last}`;
    renderUpcoming();
    render();
  }
  window.etfAdjInit = init;
  document.querySelectorAll('#ej-filter button').forEach((b) => b.addEventListener('click', () => {
    document.querySelectorAll('#ej-filter button').forEach((x) => x.classList.toggle('on', x === b));
    filter = b.dataset.f; render();
  }));
  $('ej-q').addEventListener('input', () => doc && render());
})();
