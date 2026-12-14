// 盤中均線：大盤走勢 + 每分鐘「股價在盤中均價之上／之下」家數（上市、上櫃）
(function () {
  const $ = (id) => document.getElementById(id);
  const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  const C = { up: css('--up'), down: css('--down'), text: css('--text'), muted: css('--muted'), grid: css('--grid'), line: css('--line') };
  const LIVE = 'https://raw.githubusercontent.com/1793leo/taiwan-market-dashboard/live/m/';
  const NAME = { tw: '加權指數', ot: '櫃買指數' };
  const fmt = (n, d = 0) => n == null ? '—' : n.toLocaleString('zh-TW', { minimumFractionDigits: d, maximumFractionDigits: d });
  const tpeNow = () => new Date(Date.now() + 8 * 3600e3);
  const todayStr = () => tpeNow().toISOString().slice(0, 10);
  const hmNow = () => tpeNow().toISOString().slice(11, 16);

  let mk = 'tw', doc = null, dates = [], cur = null, timer = null, charts = null;

  const ts = (date, hm) => Date.UTC(+date.slice(0, 4), +date.slice(5, 7) - 1, +date.slice(8, 10), +hm.slice(0, 2), +hm.slice(3, 5)) / 1000;

  function makeCharts() {
    const base = {
      layout: { background: { type: 'solid', color: 'transparent' }, textColor: C.muted, fontFamily: 'JetBrains Mono, monospace' },
      grid: { vertLines: { color: C.grid }, horzLines: { color: C.grid } },
      rightPriceScale: { borderColor: C.line, minimumWidth: 80 },
      timeScale: { borderColor: C.line, timeVisible: true, secondsVisible: false, fixLeftEdge: true, fixRightEdge: true },
      crosshair: { mode: LightweightCharts.CrosshairMode.Normal },
      localization: { locale: 'zh-TW', timeFormatter: (t) => new Date(t * 1000).toISOString().slice(11, 16) },
      handleScroll: false, handleScale: false,
      autoSize: true,
    };
    const c1 = LightweightCharts.createChart($('chart-in1'), base);
    const c2 = LightweightCharts.createChart($('chart-in2'), base);
    const c3 = LightweightCharts.createChart($('chart-in3'), base);
    const sp = c3.addBaselineSeries({
      baseValue: { type: 'price', price: 0 }, lineWidth: 2, priceLineVisible: false,
      topLineColor: C.up, topFillColor1: C.up + '55', topFillColor2: C.up + '08',
      bottomLineColor: C.down, bottomFillColor1: C.down + '08', bottomFillColor2: C.down + '55',
      priceFormat: { type: 'custom', formatter: (v) => (v > 0 ? '+' : '') + v.toFixed(2) + '%', minMove: 0.01 },
    });
    sp.createPriceLine({ price: 0, color: C.muted, lineWidth: 1, lineStyle: 2, axisLabelVisible: false });
    const idx = c1.addLineSeries({ color: '#f5c518', lineWidth: 2, priceLineVisible: false });
    idx.priceScale().applyOptions({ scaleMargins: { top: 0.08, bottom: 0.3 } });
    const vol = c1.addHistogramSeries({ color: '#c026d3', priceScaleId: 'vol', priceFormat: { type: 'volume' }, lastValueVisible: false, priceLineVisible: false });
    c1.priceScale('vol').applyOptions({ scaleMargins: { top: 0.75, bottom: 0 } });
    const up = c2.addLineSeries({ color: C.up, lineWidth: 2, priceLineVisible: false, priceFormat: { type: 'price', precision: 0, minMove: 1 } });
    const dn = c2.addLineSeries({ color: C.down, lineWidth: 2, priceLineVisible: false, priceFormat: { type: 'price', precision: 0, minMove: 1 } });
    // 兩張圖時間軸同步
    const sync = (a, b) => a.timeScale().subscribeVisibleLogicalRangeChange((r) => r && b.timeScale().setVisibleLogicalRange(r));
    sync(c1, c2); sync(c2, c1); sync(c2, c3); sync(c3, c2);
    const out = { c1, c2, c3, idx, vol, up, dn, sp, prevLine: null };
    // 查價線（十字線）同步：在任一張圖移動時，另一張圖同一時間也顯示查價線
    let syncing = false;
    const follow = (src, dst) => src.subscribeCrosshairMove((p) => {
      legend(p && p.time ? p.time : null);
      if (syncing) return;
      syncing = true;
      const r = p && p.time ? rows.find((x) => x.time === p.time) : null;
      for (const [d, s, k] of dst) {
        if (r && r[k] != null) d.setCrosshairPosition(r[k], p.time, s);
        else d.clearCrosshairPosition();
      }
      syncing = false;
    });
    follow(c1, [[c2, up, 'up'], [c3, sp, 'sp']]);
    follow(c2, [[c1, idx, 'idx'], [c3, sp, 'sp']]);
    follow(c3, [[c1, idx, 'idx'], [c2, up, 'up']]);
    return out;
  }

  let rows = [];
  function render() {
    if (!doc || !doc.points) return;
    if (!charts) charts = makeCharts();
    const d = doc.date;
    const pts = doc.points.filter((p) => p[mk]);
    const pv0 = doc.prev || {};
    rows = pts.map((p, i) => {
      const v = p[mk], pv = i ? pts[i - 1][mk] : null;
      const tw = p.tw && p.tw[5], r50 = p.e50 && pv0.e50 ? (p.e50 / pv0.e50 - 1) * 100 : null;
      const rtw = tw && pv0.tw ? (tw / pv0.tw - 1) * 100 : null;
      return { time: ts(d, p.t), t: p.t, est: !!p.e, up: v[0], dn: v[1], eq: v[2], n: v[3], turn: v[4], idx: v[5],
        bar: pv ? Math.max(0, (v[4] - pv[4]) / 100) : null,
        e50: p.e50, r50, rtw, sp: r50 != null && rtw != null ? +(r50 - rtw).toFixed(3) : null };
    });
    // 09:30–13:30 整段時間軸（空白部分預留）
    const blank = [];
    for (let m = 9 * 60 + 30; m <= 13 * 60 + 30; m++) {
      const hm = `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`;
      blank.push(ts(d, hm));
    }
    const have = new Set(rows.map((r) => r.time));
    const withBlank = (arr) => [...arr, ...blank.filter((t) => !have.has(t)).map((time) => ({ time }))].sort((a, b) => a.time - b.time);
    charts.idx.setData(withBlank(rows.filter((r) => r.idx != null).map((r) => ({ time: r.time, value: r.idx }))));
    charts.vol.setData(rows.filter((r) => r.bar != null).map((r) => ({ time: r.time, value: r.bar })));
    // 回推估算的分鐘用淡色顯示
    const fade = (c) => c + '66';
    charts.up.setData(withBlank(rows.map((r) => ({ time: r.time, value: r.up, ...(r.est ? { color: fade(C.up) } : {}) }))));
    charts.dn.setData(rows.map((r) => ({ time: r.time, value: r.dn, ...(r.est ? { color: fade(C.down) } : {}) })));
    charts.sp.setData(withBlank(rows.filter((r) => r.sp != null).map((r) => ({ time: r.time, value: r.sp }))));
    const prev = (doc.prev || {})[mk];
    if (charts.prevLine) charts.idx.removePriceLine(charts.prevLine);
    charts.prevLine = prev ? charts.idx.createPriceLine({ price: prev, color: C.muted, lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: '昨收' }) : null;
    charts.c1.timeScale().fitContent(); charts.c2.timeScale().fitContent(); charts.c3.timeScale().fitContent();

    const last = rows[rows.length - 1];
    $('in-idxname').textContent = NAME[mk];
    if (last) {
      $('in-idx').textContent = fmt(last.idx, 2);
      const ch = prev && last.idx ? last.idx - prev : null;
      $('in-idxchg').innerHTML = ch == null ? '—' : `<span class="${ch > 0 ? 'up' : ch < 0 ? 'down' : ''}">${ch > 0 ? '▲' : ch < 0 ? '▼' : ''}${fmt(Math.abs(ch), 2)}（${fmt(ch / prev * 100, 2)}%）</span>`;
      $('in-up').textContent = `${fmt(last.up)} 家`;
      $('in-upp').textContent = last.n ? `${fmt(last.up / last.n * 100, 1)}% · ${last.t}` : '—';
      $('in-dn').textContent = `${fmt(last.dn)} 家`;
      $('in-dnp').textContent = last.n ? `${fmt(last.dn / last.n * 100, 1)}% · ${last.t}` : '—';
      $('in-turn').textContent = `${fmt(last.turn / 100, 0)} 億`;
      $('in-eq').textContent = `平盤（等於均價）${fmt(last.eq)} 家 · 統計 ${fmt(last.n)} 家`;
    } else {
      ['in-idx', 'in-up', 'in-dn', 'in-turn'].forEach((id) => { $(id).textContent = '—'; });
      ['in-idxchg', 'in-upp', 'in-dnp', 'in-eq'].forEach((id) => { $(id).textContent = '09:30 開始統計'; });
    }
    legend(null);
  }

  function legend(time) {
    const r = time == null ? rows[rows.length - 1] : rows.find((x) => x.time === time);
    const sgn = (v) => v == null ? '—' : `<span class="${v > 0 ? 'up' : v < 0 ? 'down' : ''}">${v > 0 ? '+' : ''}${fmt(v, 2)}%</span>`;
    $('lg-in3').innerHTML = !r ? '<b>0050 漲跌幅 − 加權指數漲跌幅</b>' : (r.sp == null
      ? `<b>0050 漲跌幅 − 加權指數漲跌幅</b> <span class="muted">${r.t} 尚無 0050 資料</span>`
      : `<b>0050 漲跌幅 − 加權指數漲跌幅</b> <span class="muted">${r.t}</span> <b>${sgn(r.sp)}</b>
        <span class="muted">0050 ${fmt(r.e50, 2)}</span> ${sgn(r.r50)} <span class="muted">加權</span> ${sgn(r.rtw)}`);
    if (!r) { $('lg-in1').innerHTML = `<b>${NAME[mk]}</b>`; $('lg-in2').innerHTML = '<b>股價在盤中均價上／下家數</b>'; return; }
    $('lg-in1').innerHTML = `<b>${NAME[mk]}</b> <span class="muted">${r.t}</span> <b style="color:#f5c518">${fmt(r.idx, 2)}</b>
      <span class="muted">每分鐘成交值</span> <b style="color:#c026d3">${r.bar == null ? '—' : fmt(r.bar, 1) + ' 億'}</b>`;
    $('lg-in2').innerHTML = `<b>股價在盤中均價上／下家數</b> <span class="muted">${r.t}${r.est ? '（回推估算）' : ''}</span>
      <span class="up">均價上 <b>${fmt(r.up)}</b></span> <span class="down">均價下 <b>${fmt(r.dn)}</b></span>
      <span class="muted">平 ${fmt(r.eq)} · 上 / 下 ＝ ${r.dn ? fmt(r.up / r.dn, 2) : '—'}</span>`;
  }

  const isLiveWindow = () => {
    const w = tpeNow().getUTCDay();
    const hm = hmNow();
    return w >= 1 && w <= 5 && hm >= '09:25' && hm <= '13:45';
  };

  // live 分支每分鐘存一個 m/HHMM.json（同一網址會被 CDN 快取 5 分鐘，所以依時間組出最新檔名）
  async function loadLive() {
    const now = tpeNow();
    const tries = [];
    if (hmNow() > '13:30') tries.push('1330');
    for (let k = 1; k <= 6; k++) {
      const t = new Date(now.getTime() - k * 60e3).toISOString().slice(11, 16);
      if (t >= '09:30' && t <= '13:30') tries.push(t.replace(':', ''));
    }
    for (const n of tries) {
      try {
        const r = await fetch(`${LIVE}${n}.json`, { cache: 'no-store' });
        if (!r.ok) continue;
        const j = await r.json();
        if (j && j.date === todayStr()) return j;
      } catch (e) { /* 試下一個 */ }
    }
    return null;
  }

  async function show(date) {
    cur = date;
    clearInterval(timer);
    if (date === todayStr()) {
      const j = await loadLive();
      if (j) doc = j;
      else {
        try { doc = await (await fetch(`data/intraday/${date}.json`, { cache: 'no-cache' })).json(); } catch (e) { doc = { date, points: [] }; }
      }
      const live = isLiveWindow() && hmNow() < '13:35';
      $('in-status').textContent = live ? '盤中即時 · 每分鐘更新' : (doc.points.length ? '今日收盤' : '今日尚無資料');
      $('in-status').classList.toggle('live', live);
      if (isLiveWindow()) {
        timer = setInterval(async () => {
          const k = await loadLive();
          if (k && cur === date) { doc = k; render(); $('in-time').textContent = `最後更新 ${doc.updated || ''}`; }
          if (!isLiveWindow()) { clearInterval(timer); $('in-status').textContent = '今日收盤'; $('in-status').classList.remove('live'); }
        }, 60e3);
      }
    } else {
      doc = await (await fetch(`data/intraday/${date}.json`, { cache: 'no-cache' })).json();
      $('in-status').textContent = '歷史紀錄';
      $('in-status').classList.remove('live');
    }
    $('in-time').textContent = doc.updated ? `最後更新 ${doc.updated}` : '';
    render();
  }

  let started = false;
  async function init() {
    if (started) return;
    started = true;
    try { dates = await (await fetch('data/intraday/index.json', { cache: 'no-cache' })).json(); } catch (e) { dates = []; }
    const t = todayStr(), w = tpeNow().getUTCDay();
    if (w >= 1 && w <= 5 && hmNow() >= '09:25' && !dates.includes(t)) dates.push(t);
    const wk = (d) => '日一二三四五六'[new Date(d + 'T00:00:00+08:00').getDay()];
    $('in-date').innerHTML = [...dates].reverse().map((d) => `<option value="${d}">${d}（${wk(d)}）${d === t ? ' 今日' : ''}</option>`).join('')
      || '<option>尚無資料</option>';
    $('in-date').addEventListener('change', () => show($('in-date').value));
    if (dates.length) await show(dates[dates.length - 1]);
    else $('in-status').textContent = '尚無資料';
  }

  document.querySelectorAll('#in-mk button').forEach((b) => b.addEventListener('click', () => {
    document.querySelectorAll('#in-mk button').forEach((x) => x.classList.toggle('on', x === b));
    mk = b.dataset.m;
    render();
  }));
  // 切到此分頁時才載入
  document.querySelectorAll('.tab').forEach((t) => t.addEventListener('click', () => { if (t.dataset.tab === 'intra') init(); }));
})();
