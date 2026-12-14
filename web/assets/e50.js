// 0050強度：每分鐘「0050 漲跌幅 − 0056 漲跌幅」（資料與盤中均線共用：live 分支 m/HHMM.json、data/intraday/）
(function () {
  const $ = (id) => document.getElementById(id);
  const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  const C = { up: css('--up'), down: css('--down'), muted: css('--muted'), grid: css('--grid'), line: css('--line') };
  const LIVE = 'https://raw.githubusercontent.com/1793leo/taiwan-market-dashboard/live/m/';
  const fmt = (n, d = 2) => n == null ? '—' : n.toLocaleString('zh-TW', { minimumFractionDigits: d, maximumFractionDigits: d });
  const sgn = (v, unit = '%') => v == null ? '—' : `<span class="${v > 0 ? 'up' : v < 0 ? 'down' : ''}">${v > 0 ? '+' : ''}${fmt(v)}${unit}</span>`;
  const tpeNow = () => new Date(Date.now() + 8 * 3600e3);
  const todayStr = () => tpeNow().toISOString().slice(0, 10);
  const hmNow = () => tpeNow().toISOString().slice(11, 16);
  const ts = (date, hm) => Date.UTC(+date.slice(0, 4), +date.slice(5, 7) - 1, +date.slice(8, 10), +hm.slice(0, 2), +hm.slice(3, 5)) / 1000;

  let doc = null, cur = null, timer = null, chart = null, series = null, rows = [];

  function make() {
    chart = LightweightCharts.createChart($('chart-e5'), {
      layout: { background: { type: 'solid', color: 'transparent' }, textColor: C.muted, fontFamily: 'JetBrains Mono, monospace' },
      grid: { vertLines: { color: C.grid }, horzLines: { color: C.grid } },
      rightPriceScale: { borderColor: C.line, minimumWidth: 80 },
      timeScale: { borderColor: C.line, timeVisible: true, secondsVisible: false, fixLeftEdge: true, fixRightEdge: true },
      crosshair: { mode: LightweightCharts.CrosshairMode.Normal },
      localization: { locale: 'zh-TW', timeFormatter: (t) => new Date(t * 1000).toISOString().slice(11, 16) },
      handleScroll: false, handleScale: false, autoSize: true,
    });
    series = chart.addBaselineSeries({
      baseValue: { type: 'price', price: 0 }, lineWidth: 2, priceLineVisible: false,
      topLineColor: C.up, topFillColor1: C.up + '55', topFillColor2: C.up + '08',
      bottomLineColor: C.down, bottomFillColor1: C.down + '08', bottomFillColor2: C.down + '55',
      priceFormat: { type: 'custom', formatter: (v) => (v > 0 ? '+' : '') + v.toFixed(2) + '%', minMove: 0.01 },
    });
    series.createPriceLine({ price: 0, color: C.muted, lineWidth: 1, lineStyle: 2, axisLabelVisible: false });
    chart.subscribeCrosshairMove((p) => legend(p && p.time ? p.time : null));
  }

  function render() {
    if (!doc) return;
    if (!chart) make();
    const d = doc.date, pv = doc.prev || {};
    rows = (doc.points || []).map((p) => {
      const tw = p.e56;
      const r50 = p.e50 && pv.e50 ? (p.e50 / pv.e50 - 1) * 100 : null;
      const rtw = tw && pv.e56 ? (tw / pv.e56 - 1) * 100 : null;
      return { time: ts(d, p.t), t: p.t, e50: p.e50, tw, r50, rtw, sp: r50 != null && rtw != null ? +(r50 - rtw).toFixed(3) : null };
    }).filter((r) => r.sp != null);
    const blank = [];
    for (let m = 9 * 60 + 30; m <= 13 * 60 + 30; m++) blank.push(ts(d, `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`));
    const have = new Set(rows.map((r) => r.time));
    series.setData([...rows.map((r) => ({ time: r.time, value: r.sp })), ...blank.filter((t) => !have.has(t)).map((time) => ({ time }))].sort((a, b) => a.time - b.time));
    chart.timeScale().fitContent();
    const last = rows[rows.length - 1];
    if (last) {
      const hi = rows.reduce((a, r) => (r.sp > a.sp ? r : a)), lo = rows.reduce((a, r) => (r.sp < a.sp ? r : a));
      $('e5-sp').innerHTML = sgn(last.sp);
      $('e5-spd').textContent = `${last.sp > 0 ? '0050 強於 0056' : last.sp < 0 ? '0050 弱於 0056' : '兩者同步'} · ${last.t}`;
      $('e5-px').textContent = fmt(last.e50);
      $('e5-pxd').innerHTML = `${sgn(last.e50 - pv.e50, '')}（${sgn(last.r50)}）`;
      $('e5-ix').textContent = fmt(last.tw);
      $('e5-ixd').innerHTML = `${sgn(last.tw - pv.e56, '')}（${sgn(last.rtw)}）`;
      $('e5-hl').innerHTML = `${sgn(hi.sp)} / ${sgn(lo.sp)}`;
      $('e5-hld').textContent = `高 ${hi.t} · 低 ${lo.t}`;
    } else {
      ['e5-sp', 'e5-px', 'e5-ix', 'e5-hl'].forEach((id) => { $(id).textContent = '—'; });
      ['e5-spd', 'e5-pxd', 'e5-ixd', 'e5-hld'].forEach((id) => { $(id).textContent = (doc.points || []).length ? '這天沒有 0050／0056 資料' : '09:30 開始統計'; });
    }
    legend(null);
  }

  function legend(time) {
    const r = time == null ? rows[rows.length - 1] : rows.find((x) => x.time === time);
    $('lg-e5').innerHTML = !r ? '<b>0050 漲跌幅 − 0056 漲跌幅</b>'
      : `<b>0050 漲跌幅 − 0056 漲跌幅</b> <span class="muted">${r.t}</span> <b>${sgn(r.sp)}</b>
         <span class="muted">0050 ${fmt(r.e50)}</span> ${sgn(r.r50)} <span class="muted">0056 ${fmt(r.tw)}</span> ${sgn(r.rtw)}`;
  }

  const isLiveWindow = () => { const w = tpeNow().getUTCDay(), hm = hmNow(); return w >= 1 && w <= 5 && hm >= '09:25' && hm <= '13:45'; };

  // 主程式盤中若尚未記錄 0050（e50），改讀備援的 live50 分支
  const hasE50 = (j) => j && (j.points || []).some((p) => p.e50 != null && p.e56 != null);
  async function loadLive() {
    const j = await loadFrom(LIVE);
    if (hasE50(j)) return j;
    const k = await loadFrom(LIVE.replace('/live/', '/live50/'));
    return hasE50(k) ? k : j;
  }
  async function loadFrom(LIVE) {
    const now = tpeNow(), tries = [];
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
      doc = await loadLive();
      if (!hasE50(doc)) {
        try { const a = await (await fetch(`data/intraday/${date}.json`, { cache: 'no-cache' })).json(); if (hasE50(a)) doc = a; } catch (e) { /* 沿用 live */ }
      }
      if (!doc) { try { doc = await (await fetch(`data/intraday/${date}.json`, { cache: 'no-cache' })).json(); } catch (e) { doc = { date, points: [] }; } }
      const live = isLiveWindow() && hmNow() < '13:35';
      $('e5-status').textContent = live ? '盤中即時 · 每分鐘更新' : (doc.points.length ? '今日收盤' : '今日尚無資料');
      $('e5-status').classList.toggle('live', live);
      if (isLiveWindow()) {
        timer = setInterval(async () => {
          const k = await loadLive();
          if (k && cur === date) { doc = k; render(); $('e5-time').textContent = `最後更新 ${doc.updated || ''}`; }
          if (!isLiveWindow()) { clearInterval(timer); $('e5-status').textContent = '今日收盤'; $('e5-status').classList.remove('live'); }
        }, 60e3);
      }
    } else {
      try { doc = await (await fetch(`data/intraday/${date}.json`, { cache: 'no-cache' })).json(); } catch (e) { doc = { date, points: [] }; }
      $('e5-status').textContent = '歷史紀錄';
      $('e5-status').classList.remove('live');
    }
    $('e5-time').textContent = doc.updated ? `最後更新 ${doc.updated}` : '';
    render();
  }

  // 日級別：每日收盤 0050 漲跌幅 − 0056 漲跌幅
  let drows = [];
  async function daily() {
    let j;
    try { j = await (await fetch('data/e50_daily.json', { cache: 'no-cache' })).json(); } catch (e) { return; }
    drows = j.rows.map((r) => ({ date: r[0], e50: r[1], r50: r[2], tw: r[3], rtw: r[4], sp: r[5] }));  // tw/rtw = 0056
    const c = LightweightCharts.createChart($('chart-e5d'), {
      layout: { background: { type: 'solid', color: 'transparent' }, textColor: C.muted, fontFamily: 'JetBrains Mono, monospace' },
      grid: { vertLines: { color: C.grid }, horzLines: { color: C.grid } },
      rightPriceScale: { borderColor: C.line, minimumWidth: 80 },
      timeScale: { borderColor: C.line, fixLeftEdge: true, fixRightEdge: true },
      crosshair: { mode: LightweightCharts.CrosshairMode.Normal },
      localization: { locale: 'zh-TW' }, autoSize: true,
    });
    const s = c.addBaselineSeries({
      baseValue: { type: 'price', price: 0 }, lineWidth: 2, priceLineVisible: false,
      topLineColor: C.up, topFillColor1: 'transparent', topFillColor2: 'transparent',
      bottomLineColor: C.down, bottomFillColor1: 'transparent', bottomFillColor2: 'transparent',
      priceFormat: { type: 'custom', formatter: (v) => (v > 0 ? '+' : '') + v.toFixed(2) + '%', minMove: 0.01 },
    });
    s.createPriceLine({ price: 0, color: C.muted, lineWidth: 1, lineStyle: 2, axisLabelVisible: false });
    s.setData(drows.map((r) => ({ time: r.date, value: r.sp })));
    c.timeScale().fitContent();
    const lg = (r) => {
      const n = drows.length, pos = drows.filter((x) => x.sp > 0).length;
      $('lg-e5d').innerHTML = !r ? '<b>日級別：0050 漲跌幅 − 0056 漲跌幅</b>'
        : `<b>日級別：0050 漲跌幅 − 0056 漲跌幅</b> <span class="muted">${r.date}</span> <b>${sgn(r.sp)}</b>
           <span class="muted">0050 ${fmt(r.e50)}</span> ${sgn(r.r50)} <span class="muted">0056 ${fmt(r.tw)}</span> ${sgn(r.rtw)}
           <span class="muted">· 近一年 ${n} 天中 ${pos} 天強於 0056</span>`;
    };
    // 上方：加權指數日 K（與日級別強度圖組圖連動）
    let tx = null;
    try { tx = (await (await fetch('data/dashboard.json', { cache: 'no-cache' })).json()).taiex; } catch (e) { tx = null; }
    const want = new Set(drows.map((r) => r.date));
    const krows = [];
    if (tx) tx.date.forEach((d, i) => { if (want.has(d)) krows.push({ time: d, open: tx.open[i], high: tx.high[i], low: tx.low[i], close: tx.close[i], prev: i ? tx.close[i - 1] : null }); });
    const t = LightweightCharts.createChart($('chart-e5t'), {
      layout: { background: { type: 'solid', color: 'transparent' }, textColor: C.muted, fontFamily: 'JetBrains Mono, monospace' },
      grid: { vertLines: { color: C.grid }, horzLines: { color: C.grid } },
      rightPriceScale: { borderColor: C.line, minimumWidth: 80 },
      timeScale: { borderColor: C.line, fixLeftEdge: true, fixRightEdge: true, visible: false },
      crosshair: { mode: LightweightCharts.CrosshairMode.Normal },
      localization: { locale: 'zh-TW' }, autoSize: true,
    });
    const k = t.addCandlestickSeries({ upColor: C.up, downColor: C.down, borderUpColor: C.up, borderDownColor: C.down, wickUpColor: C.up, wickDownColor: C.down, priceLineVisible: false });
    // 兩圖都放同一組日期（日級別有資料的日子），邏輯座標才對得齊
    const have = new Set(krows.map((r) => r.time));
    k.setData([...krows, ...drows.filter((r) => !have.has(r.date)).map((r) => ({ time: r.date }))].sort((a, b) => (a.time < b.time ? -1 : 1)));
    t.timeScale().fitContent();
    const lgT = (d) => {
      const r = krows.find((x) => x.time === d) || krows[krows.length - 1];
      if (!r) { $('lg-e5t').innerHTML = '<b>加權指數</b>'; return; }
      const ch = r.prev ? (r.close / r.prev - 1) * 100 : null;
      $('lg-e5t').innerHTML = `<b>加權指數</b> <span class="muted">${r.time}</span> 開 ${fmt(r.open)} 高 ${fmt(r.high)} 低 ${fmt(r.low)} 收 <b>${fmt(r.close)}</b> ${sgn(ch)}`;
    };
    const sync = (a, b) => a.timeScale().subscribeVisibleLogicalRangeChange((rg) => rg && b.timeScale().setVisibleLogicalRange(rg));
    sync(c, t); sync(t, c);
    let busy = false;
    const follow = (src, dst, ds, val) => src.subscribeCrosshairMove((p) => {
      if (busy) return;
      busy = true;
      const d = p && p.time ? (typeof p.time === 'object' ? `${p.time.year}-${String(p.time.month).padStart(2, '0')}-${String(p.time.day).padStart(2, '0')}` : p.time) : null;
      const v = d ? val(d) : null;
      if (v != null) dst.setCrosshairPosition(v, d, ds); else dst.clearCrosshairPosition();
      lg(d ? drows.find((x) => x.date === d) : drows[drows.length - 1]); lgT(d);
      busy = false;
    });
    follow(c, t, k, (d) => (krows.find((x) => x.time === d) || {}).close);
    follow(t, c, s, (d) => (drows.find((x) => x.date === d) || {}).sp);
    lg(drows[drows.length - 1]); lgT(null);
  }

  let started = false;
  async function init() {
    if (started) return;
    started = true;
    daily();
    let dates = [];
    try { dates = await (await fetch('data/intraday/index.json', { cache: 'no-cache' })).json(); } catch (e) { dates = []; }
    dates = dates.filter((d) => d >= '2026-12-14');
    const t = todayStr(), w = tpeNow().getUTCDay();
    if (w >= 1 && w <= 5 && hmNow() >= '09:25' && !dates.includes(t)) dates.push(t);
    const wk = (d) => '日一二三四五六'[new Date(d + 'T00:00:00+08:00').getDay()];
    $('e5-date').innerHTML = [...dates].reverse().map((d) => `<option value="${d}">${d}（${wk(d)}）${d === t ? ' 今日' : ''}</option>`).join('') || '<option>尚無資料</option>';
    $('e5-date').addEventListener('change', () => show($('e5-date').value));
    if (dates.length) await show(dates[dates.length - 1]);
    else $('e5-status').textContent = '尚無資料';
  }

  document.querySelectorAll('.tab').forEach((t) => t.addEventListener('click', () => { if (t.dataset.tab === 'e50') init(); }));
})();
