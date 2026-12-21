(function () {
  'use strict';

  const R = REPORT;
  const S = R.series;
  const NS = 'http://www.w3.org/2000/svg';
  const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const MONTHS_LONG = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  const COLORS = {
    ink: '#080d12',
    panel: '#0d151d',
    gold: '#e8b44c',
    goldBright: '#f4d58b',
    lime: '#c9f24b',
    limeSoft: '#ddff83',
    coral: '#ff7a66',
    slate: '#8b98a7',
    text: '#f2eddf',
    muted: '#96a1a9',
    dim: '#6f7b84',
    cash: '#3b4b5b',
    cashArea: '#1a2733'
  };

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

  function esc(value) {
    return String(value).replace(/[&<>"']/g, (ch) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
    }[ch]));
  }

  function pct(value, digits = 1, signed = true) {
    const v = Number(value) || 0;
    const sign = v < 0 ? '\u2212' : (signed && v > 0 ? '+' : '');
    return sign + Math.abs(v * 100).toFixed(digits) + '%';
  }

  function signedNum(value, digits = 2) {
    const v = Number(value) || 0;
    const sign = v < 0 ? '\u2212' : '+';
    return sign + Math.abs(v).toFixed(digits);
  }

  function money(value, digits = 2) {
    return '$' + Number(value).toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits });
  }

  function utcDate(iso) {
    return new Date(iso + 'T00:00:00Z');
  }

  function fmtDate(iso) {
    const d = utcDate(iso);
    return MONTHS_LONG[d.getUTCMonth()] + ' ' + d.getUTCDate() + ', ' + d.getUTCFullYear();
  }

  function shortDate(iso) {
    const d = utcDate(iso);
    return MONTHS[d.getUTCMonth()] + ' ' + d.getUTCDate();
  }

  function monthYear(iso) {
    const d = utcDate(iso);
    return MONTHS[d.getUTCMonth()] + " '" + String(d.getUTCFullYear()).slice(-2);
  }

  function hexToRgba(hex, alpha) {
    const clean = hex.replace('#', '');
    const full = clean.length === 3 ? clean.split('').map((c) => c + c).join('') : clean;
    const num = parseInt(full, 16);
    const r = (num >> 16) & 255;
    const g = (num >> 8) & 255;
    const b = num & 255;
    return 'rgba(' + r + ', ' + g + ', ' + b + ', ' + alpha + ')';
  }

  function debounce(fn, wait) {
    let timer = null;
    return function () {
      clearTimeout(timer);
      timer = setTimeout(fn, wait);
    };
  }

  const REGIME_BY_ID = {};
  R.regimes.forEach((reg) => { REGIME_BY_ID[reg.id] = reg; });
  const METRIC_BY_ID = {};
  R.metrics.forEach((m) => { METRIC_BY_ID[m.id] = m; });

  /* ---------- Header and footer ---------- */

  function initHeader() {
    $('#version').textContent = R.meta.version;
    $('#hero-period').textContent = monthYear(R.meta.backtest_start) + ' \u2014 ' + monthYear(R.meta.backtest_end);
    const perf = METRIC_BY_ID.midas_ape;
    $('#hero-sharpe').textContent = perf.sharpe.toFixed(2);
    $('#hero-dd').textContent = pct(perf.max_drawdown, 1, false);
    $('#evidence-note').textContent =
      fmtDate(R.meta.backtest_start) + ' \u2192 ' + fmtDate(R.meta.backtest_end) +
      ' \u00b7 ' + R.meta.days + ' sessions \u00b7 ' + R.meta.years.toFixed(1) +
      ' years \u00b7 net of costs';
    $('#github-link').href = R.meta.github;
    $('#footer-github').href = R.meta.github;
    $('#footer-disclaimer').textContent = R.meta.disclaimer;
    const generated = new Date(R.meta.generated_at);
    $('#footer-date').textContent =
      'Dashboard generated ' + MONTHS_LONG[generated.getUTCMonth()] + ' ' +
      generated.getUTCDate() + ', ' + generated.getUTCFullYear();
    const yearsEl = $('#caveat-years');
    if (yearsEl) yearsEl.textContent = R.meta.years.toFixed(1);
  }

  /* ---------- Tape ---------- */

  function initTape() {
    const t = R.tape;
    const c = R.current;
    const goldTone = t.gold_mom >= 0 ? 'up' : 'down';
    const apeTone = t.ape_mom >= 0 ? 'up' : 'down';
    const items = [
      {
        label: 'XAUUSD \u00b7 spot gold',
        dot: COLORS.gold,
        value: money(t.gold_price, 2),
        valueClass: '',
        sub: '42d <span class="' + goldTone + '">' + pct(t.gold_mom) + '</span> \u00b7 21d vol ' + pct(t.gold_vol, 1, false)
      },
      {
        label: 'Ape basket \u00b7 equal weight',
        dot: COLORS.lime,
        value: t.ape_index.toFixed(3),
        valueClass: '',
        sub: '42d <span class="' + apeTone + '">' + pct(t.ape_mom) + '</span> \u00b7 21d vol ' + pct(t.ape_vol, 1, false)
      },
      {
        label: 'Gold gate',
        dot: c.gate_open ? COLORS.lime : COLORS.coral,
        value: c.gate_open ? 'OPEN' : 'SHUT',
        valueClass: c.gate_open ? 'is-up' : 'is-down',
        sub: '42d gold trend ' + (c.gate_open ? 'positive' : 'negative')
      },
      {
        label: 'Froth gauge',
        dot: c.froth ? COLORS.coral : COLORS.lime,
        value: c.froth ? 'FROTHY' : 'CALM',
        valueClass: c.froth ? 'is-down' : 'is-up',
        sub: '7-day z-score ' + signedNum(c.froth_z, 2) + (c.froth ? ' \u00b7 tax ON' : ' \u00b7 tax off')
      }
    ];
    $('#tape-grid').innerHTML = items.map((item) =>
      '<div class="tape-item">' +
        '<div class="tape-label"><i style="background:' + item.dot + '"></i>' + esc(item.label) + '</div>' +
        '<div class="tape-value ' + item.valueClass + '">' + item.value + '</div>' +
        '<div class="tape-sub">' + item.sub + '</div>' +
      '</div>'
    ).join('');
  }

  /* ---------- Current call ---------- */

  function initCall() {
    const c = R.current;
    const reg = REGIME_BY_ID[c.regime];
    const main = $('#call-main');
    main.style.setProperty('--regime-color', reg.color);
    $('#call-light').style.background = reg.color;
    $('#call-light').style.boxShadow =
      '0 0 0 5px ' + hexToRgba(reg.color, 0.14) + ', 0 0 22px ' + hexToRgba(reg.color, 0.72);
    $('#call-date').textContent = 'AS OF ' + fmtDate(c.date);
    $('#call-condition').textContent = reg.condition;
    const nameEl = $('#call-name');
    nameEl.textContent = reg.name;
    nameEl.style.color = reg.color;
    $('#call-headline').textContent = c.headline;
    $('#call-dispatch').textContent = c.dispatch;

    const parts = [
      { cls: 'gold', w: c.target_gold },
      { cls: 'ape', w: c.target_ape },
      { cls: 'cash', w: c.target_cash }
    ];
    $('#alloc-bar').innerHTML = parts
      .filter((p) => p.w > 0.0001)
      .map((p) => '<span class="alloc-seg ' + p.cls + '" style="width:' + (p.w * 100).toFixed(2) + '%"></span>')
      .join('');
    $('#alloc-bar').setAttribute(
      'aria-label',
      'Target allocation: ' + Math.round(c.target_gold * 100) + '% gold, ' +
      Math.round(c.target_ape * 100) + '% apes, ' + Math.round(c.target_cash * 100) + '% cash'
    );
    const riskAllocated = Math.round((c.target_gold + c.target_ape) * 100);
    $('#alloc-summary').textContent = riskAllocated === 0 ? '100% cash \u00b7 risk off' : riskAllocated + '% risk allocated';
    $('#alloc-gold').textContent = Math.round(c.target_gold * 100) + '%';
    $('#alloc-ape').textContent = Math.round(c.target_ape * 100) + '%';
    $('#alloc-cash').textContent = Math.round(c.target_cash * 100) + '%';

    const coinCount = R.params.coins.length;
    const breadthUp = Math.round(c.breadth * coinCount);
    const cells = [
      {
        label: 'Gold trend \u00b7 42d',
        value: c.gold_up ? 'UP' : 'DOWN',
        sub: pct(c.gold_mom),
        cls: c.gold_up ? 'up' : 'down'
      },
      {
        label: 'Ape trend \u00b7 42d',
        value: c.ape_up ? 'UP' : 'DOWN',
        sub: pct(c.ape_mom),
        cls: c.ape_up ? 'up' : 'down'
      },
      {
        label: 'Gold vol \u00b7 21d',
        value: pct(c.gold_vol, 1, false),
        sub: 'annualized',
        cls: 'gold'
      },
      {
        label: 'Ape vol \u00b7 21d',
        value: pct(c.ape_vol, 1, false),
        sub: 'annualized',
        cls: ''
      },
      {
        label: 'Ape breadth',
        value: breadthUp + '/' + coinCount,
        sub: 'coins above 42d trend',
        cls: breadthUp === 0 ? 'down' : (c.breadth > 0.5 ? 'up' : '')
      },
      {
        label: 'Froth gauge',
        value: c.froth ? 'ON' : 'OFF',
        sub: 'z ' + signedNum(c.froth_z, 2) + ' \u00b7 ' + (c.froth ? 'sleeve halved' : 'within normal'),
        cls: c.froth ? 'down' : ''
      }
    ];
    $('#signal-grid').innerHTML = cells.map((cell) =>
      '<div class="signal-cell ' + cell.cls + '">' +
        '<span class="s-label">' + cell.label + '</span>' +
        '<span class="s-value">' + cell.value + '</span>' +
        '<span class="s-sub">' + cell.sub + '</span>' +
      '</div>'
    ).join('');

    // Midas Meter
    const score = c.meter;
    $('#meter-score').textContent = score;
    const arc = $('#meter-arc');
    arc.style.strokeDasharray = score + ' 100';
    arc.style.stroke = score >= 50 ? COLORS.lime : COLORS.gold;
    $('#meter-label').textContent = c.meter_label;

    const gate = $('#meter-gate');
    gate.textContent = c.gate_open ? 'GOLD GATE \u00b7 OPEN' : 'GOLD GATE \u00b7 SHUT';
    gate.style.color = c.gate_open ? COLORS.lime : COLORS.coral;
    gate.style.borderColor = c.gate_open ? 'rgba(201,242,75,.32)' : 'rgba(255,122,102,.34)';
    gate.style.background = c.gate_open ? 'rgba(201,242,75,.07)' : 'rgba(255,122,102,.07)';

    let copy;
    if (!c.gate_open) {
      copy = c.ape_heat > 35
        ? 'Gold is below trend, so ape permission is capped at 35. Raw heat was ' + Math.round(c.ape_heat) + '. The gate overrides the gauge.'
        : 'Gold is below trend, so the gate is shut. Even a calm, sober ape tape gets no capital until gold turns.';
    } else if (score < 31) {
      copy = 'Ape permission is minimal. Gold is the only eligible risk.';
    } else if (score < 50) {
      copy = 'Ape permission is limited. The full sleeve is not open.';
    } else if (score < 75) {
      copy = 'Apes have partial permission. Watch the gold gate and the froth reading.';
    } else {
      copy = 'Ape permission is high. The full sleeve is eligible, subject to the Froth Tax.';
    }
    $('#meter-copy').textContent = copy;

    const comps = [
      { label: 'Ape trend', value: c.meter_components.trend, max: 35, color: COLORS.lime },
      { label: 'Breadth', value: c.meter_components.breadth, max: 25, color: COLORS.gold },
      { label: 'Calm', value: c.meter_components.calm, max: 20, color: '#9db7c9' },
      { label: 'Sobriety', value: c.meter_components.sobriety, max: 20, color: COLORS.gold }
    ];
    $('#meter-components').innerHTML = comps.map((comp) =>
      '<div class="comp-row">' +
        '<span class="comp-label">' + comp.label + '</span>' +
        '<div class="comp-bar"><span style="width:' + clamp((comp.value / comp.max) * 100, 0, 100).toFixed(1) +
          '%;background:' + comp.color + '"></span></div>' +
        '<strong>' + Math.round(comp.value) + ' / ' + comp.max + '</strong>' +
      '</div>'
    ).join('');
  }

  /* ---------- Playbook ---------- */

  function initRegimes() {
    const grid = $('#regime-grid');
    grid.innerHTML = R.regimes.map((reg) => {
      let gold = 0;
      let ape = 0;
      if (reg.id === 'midas_party') {
        gold = 1 - R.params.ape_sleeve;
        ape = R.params.ape_sleeve;
      } else if (reg.id === 'gold_vault') {
        gold = 1;
      }
      const mini = [];
      if (gold > 0) mini.push('<span class="mg" style="width:' + (gold * 100).toFixed(1) + '%"></span>');
      if (ape > 0) mini.push('<span class="ma" style="width:' + (ape * 100).toFixed(1) + '%"></span>');
      if (gold + ape < 1) mini.push('<span class="mc" style="width:' + ((1 - gold - ape) * 100).toFixed(1) + '%"></span>');
      return '<article class="regime-card' + (reg.is_current ? ' is-current' : '') + '" style="--regime-color:' + reg.color + '">' +
        '<div class="regime-top"><span class="regime-cond">' + reg.condition + '</span>' +
          (reg.is_current ? '<span class="now-badge">NOW</span>' : '') + '</div>' +
        '<h3 style="color:' + reg.color + '">' + esc(reg.name) + '</h3>' +
        '<p>' + esc(reg.description) + '</p>' +
        '<div class="regime-action">' + esc(reg.action) + '</div>' +
        '<div class="mini-alloc" aria-hidden="true">' + mini.join('') + '</div>' +
        '<div class="regime-foot"><span>' + Math.round(reg.share * 100) + '% of closes</span><span>' + reg.days + ' closes</span></div>' +
      '</article>';
    }).join('');
  }

  /* ---------- Scorecard and recent calls ---------- */

  function initScorecard() {
    const rowColors = {
      midas_ape: COLORS.lime,
      xauusd: COLORS.gold,
      static_80_20: COLORS.slate,
      ape_basket: COLORS.coral,
      gold_timer: '#d5c39b'
    };
    $('#score-table tbody').innerHTML = R.metrics.map((m) => {
      const color = rowColors[m.id] || COLORS.slate;
      return '<tr class="' + (m.is_strategy ? 'is-strategy' : '') + '">' +
        '<td><div class="row-name"><span class="row-dot" style="background:' + color + '"></span>' +
          '<strong>' + esc(m.name) + '</strong>' +
          (m.is_strategy ? '<span class="tag-inline">strategy</span>' : '') +
        '</div></td>' +
        '<td class="num' + (m.total_return < 0 ? ' neg' : '') + '">' + pct(m.total_return) + '</td>' +
        '<td class="num' + (m.cagr < 0 ? ' neg' : '') + '">' + pct(m.cagr) + '</td>' +
        '<td class="num">' + pct(m.volatility, 1, false) + '</td>' +
        '<td class="num' + (m.sharpe < 0 ? ' neg' : ' strong') + '">' + m.sharpe.toFixed(2) + '</td>' +
        '<td class="num neg">' + pct(m.max_drawdown, 1, false) + '</td>' +
      '</tr>';
    }).join('');

    const bs = R.meta.bootstrap;
    const st = R.stats;
    $('#score-notes').innerHTML =
      '90% block-bootstrap interval for Sharpe: <strong>' + bs.sharpe_ci90[0].toFixed(2) + '\u2013' +
      bs.sharpe_ci90[1].toFixed(2) + '</strong>; CAGR <strong>' + pct(bs.cagr_ci90[0]) + ' to ' +
      pct(bs.cagr_ci90[1]) + '</strong>. Costs: <strong>10 bps</strong> gold and <strong>40 bps</strong> ' +
      'per memecoin trade, equal to <strong>' + pct(st.total_cost, 1, false) + '</strong> of starting capital over ' +
      R.meta.years.toFixed(1) + ' years. Long only, no leverage, weekly rebalance.';

    $('#recent-table tbody').innerHTML = R.rebalances.map((row) => {
      const reg = REGIME_BY_ID[row.regime];
      const costBps = row.cost * 10000;
      return '<tr>' +
        '<td>' + shortDate(row.signal_date) + '</td>' +
        '<td><span class="regime-pill"><i style="background:' + reg.color + '"></i>' + esc(reg.name) + '</span>' +
          (row.froth ? '<span class="froth-chip" title="Froth Tax active">F</span>' : '') + '</td>' +
        '<td class="num">' + Math.round(row.gold * 100) + '%</td>' +
        '<td class="num">' + Math.round(row.ape * 100) + '%</td>' +
        '<td class="num">' + costBps.toFixed(1) + ' bp</td>' +
      '</tr>';
    }).join('');

    $('#recent-notes').innerHTML =
      'Froth Tax active on <strong>' + st.froth_days + '</strong> of ' + R.meta.days + ' sessions \u00b7 turnover ' +
      '<strong>' + st.turnover_annual.toFixed(1) + '\u00d7</strong> per year \u00b7 average weights <strong>' +
      Math.round(st.avg_gold * 100) + '% gold / ' + Math.round(st.avg_ape * 100) + '% apes / ' +
      Math.round(st.avg_cash * 100) + '% cash</strong>.';
  }

  /* ---------- Heatmaps ---------- */

  function initHeat() {
    const lookup = { strategy: {}, gold: {} };
    const yearSet = new Set();
    let maxAbs = 0.05;
    R.monthly.forEach((row) => {
      const year = row.month.slice(0, 4);
      yearSet.add(year);
      lookup.strategy[row.month] = row.strategy;
      lookup.gold[row.month] = row.gold;
      maxAbs = Math.max(maxAbs, Math.abs(row.strategy), Math.abs(row.gold));
    });
    const years = Array.from(yearSet).sort();
    const blocks = [
      { key: 'strategy', title: 'Midas Ape', dot: 'lime' },
      { key: 'gold', title: 'XAUUSD', dot: 'gold' }
    ];
    function cellColor(v) {
      const t = clamp(Math.abs(v) / maxAbs, 0, 1);
      return v >= 0
        ? 'rgba(201,242,75,' + (0.07 + 0.5 * t).toFixed(2) + ')'
        : 'rgba(255,122,102,' + (0.08 + 0.55 * t).toFixed(2) + ')';
    }
    $('#heat-grids').innerHTML = blocks.map((block) => {
      let grid = '<div class="heat-month"></div>' + MONTHS.map((m) => '<div class="heat-month">' + m + '</div>').join('');
      years.forEach((year) => {
        grid += '<div class="heat-year">' + year + '</div>';
        for (let month = 1; month <= 12; month += 1) {
          const key = year + '-' + String(month).padStart(2, '0');
          const value = lookup[block.key][key];
          if (value === undefined) {
            grid += '<div class="heat-cell empty" title="' + MONTHS_LONG[month - 1] + ' ' + year + ': no data">\u00b7</div>';
          } else {
            const label = (value >= 0 ? '+' : '\u2212') + Math.abs(value * 100).toFixed(1);
            grid += '<div class="heat-cell" style="background:' + cellColor(value) + '" title="' +
              MONTHS_LONG[month - 1] + ' ' + year + ': ' + pct(value, 2) + '">' + label + '</div>';
          }
        }
      });
      return '<div class="heat-block">' +
        '<div class="heat-title"><i class="sw ' + block.dot + '"></i><span>' + block.title + '</span>' +
        '<span>monthly return, %</span></div>' +
        '<div class="heat-scroll"><div class="heatmap" style="grid-template-columns:44px repeat(12,minmax(46px,1fr))">' +
        grid + '</div></div></div>';
    }).join('');
  }

  /* ---------- Lab tables and callout ---------- */

  function sharpeCell(value, maxValue) {
    const width = clamp(value / maxValue, 0, 1) * 100;
    return '<div class="sharpe-cell"><div class="sharpe-bar"><span style="width:' + width.toFixed(1) + '%"></span></div>' +
      '<span class="sharpe-num">' + value.toFixed(2) + '</span></div>';
  }

  function initLab() {
    const sensRows = R.sensitivity.rows;
    const sensMax = Math.max(1.5, Math.ceil(Math.max.apply(null, sensRows.map((r) => r.sharpe)) * 2) / 2);
    $('#sens-sub').textContent = 'Same window: ' + fmtDate(R.sensitivity.start) + ' \u2192 ' + fmtDate(R.sensitivity.end);
    $('#sens-table tbody').innerHTML = sensRows.map((row) =>
      '<tr class="' + (row.is_default ? 'is-default' : '') + '">' +
        '<td><strong>' + row.lookback + 'd</strong>' + (row.is_default ? '<span class="tag-inline">default</span>' : '') + '</td>' +
        '<td class="num">' + pct(row.cagr) + '</td>' +
        '<td class="num neg">' + pct(row.max_drawdown, 1, false) + '</td>' +
        '<td class="num">' + sharpeCell(row.sharpe, sensMax) + '</td>' +
      '</tr>'
    ).join('');
    const sharpes = sensRows.map((r) => r.sharpe);
    const benchmark = sensRows[0];
    $('#sens-note').innerHTML =
      'Every row uses the same window and the same gold benchmark (Sharpe <strong>' + benchmark.gold_sharpe.toFixed(2) +
      '</strong>, max drawdown <strong>' + pct(benchmark.gold_max_drawdown, 1, false) +
      '</strong>). The result is not uniform: Sharpe ranges from <strong>' + Math.min.apply(null, sharpes).toFixed(2) +
      '</strong> to <strong>' + Math.max.apply(null, sharpes).toFixed(2) + '</strong>. The slowest settings were the weakest in this sample.';

    const ablRows = R.ablations.rows;
    const ablMax = Math.max(1.5, Math.ceil(Math.max.apply(null, ablRows.map((r) => r.sharpe)) * 2) / 2);
    $('#abl-sub').textContent = 'Default window: ' + fmtDate(R.ablations.start) + ' \u2192 ' + fmtDate(R.ablations.end);
    $('#abl-table tbody').innerHTML = ablRows.map((row) =>
      '<tr class="' + (row.is_default ? 'is-default' : '') + '">' +
        '<td>' + esc(row.label) + (row.is_default ? '<span class="tag-inline">base</span>' : '') + '</td>' +
        '<td class="num">' + pct(row.cagr) + '</td>' +
        '<td class="num neg">' + pct(row.max_drawdown, 1, false) + '</td>' +
        '<td class="num">' + sharpeCell(row.sharpe, ablMax) + '</td>' +
      '</tr>'
    ).join('');
    const byId = {};
    ablRows.forEach((row) => { byId[row.id] = row; });
    const full = byId.full;
    const gate = byId.gate_open;
    const froth = byId.no_froth;
    const noApe = byId.no_ape_sleeve;
    $('#abl-note').innerHTML =
      'Opening the gold gate in Ape Mirage cuts Sharpe from <strong>' + full.sharpe.toFixed(2) + '</strong> to <strong>' +
      gate.sharpe.toFixed(2) + '</strong> (CAGR ' + pct(full.cagr) + ' \u2192 ' + pct(gate.cagr) +
      '). The Froth Tax moves Sharpe from <strong>' + froth.sharpe.toFixed(2) + '</strong> to <strong>' + full.sharpe.toFixed(2) +
      '</strong>; it is a risk rule, not the alpha engine. Removing the ape sleeve entirely leaves Sharpe at <strong>' +
      noApe.sharpe.toFixed(2) + '</strong>.';

    const bs = R.meta.bootstrap;
    $('#lab-callout').innerHTML =
      '<div class="ci-badge"><span>90% interval</span><strong>Block bootstrap</strong></div>' +
      '<div><h3>A wide shadow.</h3><p>Resampling 10-session blocks ' + bs.n_boot.toLocaleString('en-US') +
      ' times puts the Sharpe ratio between <strong>' + bs.sharpe_ci90[0].toFixed(2) + ' and ' + bs.sharpe_ci90[1].toFixed(2) +
      '</strong>, and CAGR between <strong>' + pct(bs.cagr_ci90[0]) + ' and ' + pct(bs.cagr_ci90[1]) +
      '</strong>. That is honest: ' + R.meta.years.toFixed(1) + ' years cannot prove an edge. It can show that the rules are coherent ' +
      'and the risk budget behaved as designed.</p></div>';
    const caveat = $('#caveat-ci');
    if (caveat) caveat.textContent = bs.sharpe_ci90[0].toFixed(2) + '\u2013' + bs.sharpe_ci90[1].toFixed(2);
  }

  /* ---------- Research cards ---------- */

  function initPapers() {
    $('#paper-grid').innerHTML = R.papers.map((paper) =>
      '<article class="paper-card panel">' +
        '<div class="paper-top"><span class="paper-num">' + esc(paper.number) + '</span>' +
          '<span class="paper-tag">' + esc(paper.tag) + '</span></div>' +
        '<h3>' + esc(paper.title) + '</h3>' +
        '<p class="paper-authors">' + esc(paper.authors) + ' (' + esc(paper.year) + ')</p>' +
        '<p class="paper-journal">' + esc(paper.journal) + '</p>' +
        '<div class="paper-use"><span>In Midas Ape</span><p>' + esc(paper.use) + '</p></div>' +
        '<p class="paper-caveat">Caveat: ' + esc(paper.caveat) + '</p>' +
        '<a class="paper-doi" href="' + esc(paper.url) + '" target="_blank" rel="noopener">DOI ' + esc(paper.doi) + ' \u2197</a>' +
      '</article>'
    ).join('');
  }

  /* ---------- Chart engine: line chart ---------- */

  function drawLineChart(container, tooltip, cfg) {
    const w = Math.max(300, Math.floor(container.clientWidth));
    const h = Math.max(230, Math.floor(container.clientHeight));
    const compact = w < 540;
    const m = { top: 16, right: compact ? 10 : 16, bottom: 30, left: compact ? 44 : 56 };
    const plotW = Math.max(10, w - m.left - m.right);
    const plotH = Math.max(10, h - m.top - m.bottom);
    const dates = cfg.dates;
    const n = dates.length;
    const active = cfg.series.filter((s) => s.visible);
    if (!active.length || n < 2) return;

    tooltip.classList.remove('is-on');
    let svg = container.querySelector('svg.chart-svg');
    if (!svg) {
      svg = document.createElementNS(NS, 'svg');
      svg.setAttribute('class', 'chart-svg');
      container.insertBefore(svg, tooltip);
    }
    svg.setAttribute('viewBox', '0 0 ' + w + ' ' + h);
    svg.setAttribute('width', w);
    svg.setAttribute('height', h);
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', cfg.ariaLabel);

    const x = (i) => m.left + (i / (n - 1)) * plotW;
    const d0 = cfg.domain[0];
    const d1 = cfg.domain[1];
    const transform = cfg.log ? Math.log : (v) => v;
    const f0 = transform(d0);
    const f1 = transform(d1);
    const span = f1 - f0 || 1;
    const y = (v) => m.top + plotH - ((transform(v) - f0) / span) * plotH;
    const base = m.top + plotH;

    let defs = '';
    active.filter((s) => s.fill).forEach((s) => {
      defs += '<linearGradient id="' + cfg.id + '-' + s.id + '" x1="0" y1="0" x2="0" y2="1">' +
        '<stop offset="0%" stop-color="' + s.color + '" stop-opacity="' + (s.fillOpacity == null ? 0.2 : s.fillOpacity) + '"/>' +
        '<stop offset="100%" stop-color="' + s.color + '" stop-opacity="0"/>' +
      '</linearGradient>';
    });

    let html = '<defs>' + defs + '</defs>';

    cfg.ticks.forEach((tick) => {
      const yy = y(tick);
      html += '<line class="' + (Math.abs(tick) < 1e-9 && cfg.zeroEmphasis ? 'zero-line' : 'grid-line') +
        '" x1="' + m.left + '" x2="' + (w - m.right) + '" y1="' + yy.toFixed(1) + '" y2="' + yy.toFixed(1) + '"/>';
      html += '<text x="' + (m.left - 8) + '" y="' + (yy + 3.5).toFixed(1) + '" text-anchor="end">' +
        esc(cfg.formatY(tick)) + '</text>';
    });

    const tickCount = compact ? 3 : 6;
    const seen = new Set();
    for (let k = 0; k < tickCount; k += 1) {
      const idx = Math.round((k * (n - 1)) / (tickCount - 1));
      if (seen.has(idx)) continue;
      seen.add(idx);
      const xx = x(idx);
      html += '<line class="grid-line" x1="' + xx.toFixed(1) + '" x2="' + xx.toFixed(1) + '" y1="' + m.top + '" y2="' + base + '" opacity="0.55"/>';
      const anchor = idx === 0 ? 'start' : (idx === n - 1 ? 'end' : 'middle');
      html += '<text x="' + xx.toFixed(1) + '" y="' + (h - 8) + '" text-anchor="' + anchor + '">' + monthYear(dates[idx]) + '</text>';
    }

    active.forEach((s) => {
      if (!s.fill) return;
      let d = '';
      s.values.forEach((v, i) => {
        d += (i === 0 ? 'M' : 'L') + x(i).toFixed(1) + ',' + y(v).toFixed(1) + ' ';
      });
      d += 'L' + x(n - 1).toFixed(1) + ',' + base + ' L' + x(0).toFixed(1) + ',' + base + ' Z';
      html += '<path d="' + d + '" fill="url(#' + cfg.id + '-' + s.id + ')"/>';
    });

    active.forEach((s) => {
      let d = '';
      s.values.forEach((v, i) => {
        d += (i === 0 ? 'M' : 'L') + x(i).toFixed(1) + ',' + y(v).toFixed(1) + ' ';
      });
      html += '<path d="' + d + '" fill="none" stroke="' + s.color + '" stroke-width="' + (s.width || 2) +
        '" stroke-linejoin="round" stroke-linecap="round"' +
        (s.dash ? ' stroke-dasharray="' + s.dash + '"' : '') + '/>';
    });

    active.forEach((s) => {
      html += '<circle cx="' + x(n - 1).toFixed(1) + '" cy="' + y(s.values[n - 1]).toFixed(1) +
        '" r="3.2" fill="' + s.color + '" stroke="' + COLORS.ink + '" stroke-width="1.5"/>';
    });

    html += '<line class="crosshair" x1="0" x2="0" y1="' + m.top + '" y2="' + base + '" visibility="hidden"/>';
    html += '<g class="hover-dots"></g>';
    html += '<rect class="hover-zone" x="' + m.left + '" y="' + m.top + '" width="' + plotW + '" height="' + plotH + '" fill="transparent"/>';
    svg.innerHTML = html;

    const cross = svg.querySelector('.crosshair');
    const dots = svg.querySelector('.hover-dots');
    svg.style.cursor = 'crosshair';

    svg.onmousemove = function (ev) {
      const rect = svg.getBoundingClientRect();
      const px = ((ev.clientX - rect.left) / rect.width) * w;
      if (px < m.left - 3 || px > w - m.right + 3) {
        svg.onmouseleave();
        return;
      }
      const idx = clamp(Math.round(((px - m.left) / plotW) * (n - 1)), 0, n - 1);
      const xx = x(idx);
      cross.setAttribute('x1', xx);
      cross.setAttribute('x2', xx);
      cross.setAttribute('visibility', 'visible');
      dots.innerHTML = active.map((s) =>
        '<circle cx="' + xx.toFixed(1) + '" cy="' + y(s.values[idx]).toFixed(1) +
        '" r="4" fill="' + s.color + '" stroke="' + COLORS.ink + '" stroke-width="2"/>'
      ).join('');
      tooltip.innerHTML = '<div class="tt-date">' + fmtDate(dates[idx]) + '</div>' +
        active.map((s) =>
          '<div class="tt-row"><span><i style="background:' + s.color + '"></i>' + esc(s.label) +
          '</span><strong>' + esc(cfg.formatTip(s.values[idx])) + '</strong></div>'
        ).join('');
      tooltip.classList.add('is-on');
      const tw = tooltip.offsetWidth;
      const th = tooltip.offsetHeight;
      let left = xx + 14;
      if (left + tw > w - 4) left = xx - tw - 14;
      left = clamp(left, 4, Math.max(4, w - tw - 4));
      const py = ((ev.clientY - rect.top) / rect.height) * h;
      const top = clamp(py - th / 2, 4, Math.max(4, h - th - 4));
      tooltip.style.transform = 'translate(' + Math.round(left) + 'px,' + Math.round(top) + 'px)';
    };
    svg.onmouseleave = function () {
      cross.setAttribute('visibility', 'hidden');
      dots.innerHTML = '';
      tooltip.classList.remove('is-on');
    };
  }

  /* ---------- Growth chart ---------- */

  let renderGrowth = null;
  let renderDrawdown = null;
  let renderAllocation = null;

  function initGrowth() {
    const seriesDefs = [
      { id: 'strategy', label: 'Midas Ape', color: COLORS.lime, width: 2.8, values: S.strategy, fill: true, fillOpacity: 0.2 },
      { id: 'gold', label: 'XAUUSD', color: COLORS.gold, width: 2.2, values: S.gold },
      { id: 'static', label: 'Static 80/20', color: COLORS.slate, width: 1.6, values: S.static, dash: '5 5' },
      { id: 'ape', label: 'Ape basket', color: COLORS.coral, width: 2.0, values: S.ape }
    ];
    const state = { visible: new Set(['strategy', 'gold', 'ape']), scale: 'log' };

    const legend = $('#growth-legend');
    legend.innerHTML = seriesDefs.map((s) =>
      '<button type="button" data-series="' + s.id + '" aria-pressed="true">' +
      '<i style="background:' + s.color + '"></i>' + esc(s.label) + '</button>'
    ).join('');
    const legendButtons = $$('button', legend);

    function syncLegend() {
      legendButtons.forEach((btn) => {
        const on = state.visible.has(btn.dataset.series);
        btn.classList.toggle('is-off', !on);
        btn.setAttribute('aria-pressed', String(on));
      });
    }

    legendButtons.forEach((btn) => {
      btn.addEventListener('click', () => {
        const id = btn.dataset.series;
        if (state.visible.has(id)) {
          if (state.visible.size === 1) return;
          state.visible.delete(id);
        } else {
          state.visible.add(id);
        }
        syncLegend();
        renderGrowth();
      });
    });

    const scaleButtons = $$('.seg button');
    scaleButtons.forEach((btn) => {
      btn.addEventListener('click', () => {
        state.scale = btn.dataset.scale;
        scaleButtons.forEach((b) => b.classList.toggle('is-active', b === btn));
        renderGrowth();
      });
    });

    renderGrowth = function () {
      const activeDefs = seriesDefs.filter((s) => state.visible.has(s.id));
      const allValues = [];
      activeDefs.forEach((s) => { s.values.forEach((v) => allValues.push(v)); });
      let domain;
      let ticks;
      let log;
      if (state.scale === 'log') {
        log = true;
        const minValue = Math.min.apply(null, allValues);
        const maxValue = Math.max.apply(null, allValues);
        domain = [minValue * 0.9, maxValue * 1.08];
        const candidates = [0.1, 0.15, 0.2, 0.3, 0.5, 0.75, 1, 1.25, 1.5, 2, 2.5, 3, 4, 5];
        ticks = candidates.filter((v) => v >= domain[0] && v <= domain[1]);
        if (ticks.length < 3) {
          ticks = [];
          for (let k = 1; k <= 4; k += 1) {
            const v = Math.exp(Math.log(domain[0]) + ((Math.log(domain[1]) - Math.log(domain[0])) * k) / 5);
            ticks.push(Number(v.toPrecision(2)));
          }
        }
      } else {
        log = false;
        const maxValue = Math.max.apply(null, allValues);
        const yMax = Math.max(0.5, Math.ceil(maxValue * 2) / 2);
        const step = yMax <= 1 ? 0.25 : yMax <= 5 ? 0.5 : yMax / 5;
        domain = [0, yMax];
        ticks = [];
        for (let v = 0; v <= yMax + 1e-9; v += step) ticks.push(Number(v.toFixed(4)));
      }
      drawLineChart($('#growth-chart'), $('#growth-tooltip'), {
        id: 'growth',
        dates: S.dates,
        series: seriesDefs.map((s) => Object.assign({}, s, { visible: state.visible.has(s.id) })),
        log: log,
        domain: domain,
        ticks: ticks,
        zeroEmphasis: false,
        formatY: (v) => '$' + v.toFixed(2),
        formatTip: (v) => '$' + v.toFixed(3),
        ariaLabel: 'Growth of one dollar for Midas Ape, XAUUSD, Static 80/20 and the memecoin basket'
      });
      $('#growth-sub').textContent = state.scale === 'log'
        ? 'Weekly calls, net of costs. Log scale keeps the ape collapse and the race in one frame.'
        : 'Weekly calls, net of costs. Linear scale shows the dollar value of one dollar invested.';
    };

    syncLegend();
    renderGrowth();
  }

  /* ---------- Drawdown chart ---------- */

  function initDrawdown() {
    renderDrawdown = function () {
      const strategy = S.dd_strategy;
      const gold = S.dd_gold;
      const minValue = Math.min(Math.min.apply(null, strategy), Math.min.apply(null, gold));
      const step = 0.1;
      const low = Math.floor(minValue / step) * step;
      const ticks = [];
      for (let v = low; v <= 0.00001; v += step) ticks.push(Number(v.toFixed(4)));
      if (Math.abs(ticks[ticks.length - 1]) > 1e-9) ticks.push(0);
      drawLineChart($('#dd-chart'), $('#dd-tooltip'), {
        id: 'dd',
        dates: S.dates,
        log: false,
        domain: [low, 0.03],
        ticks: ticks,
        zeroEmphasis: true,
        series: [
          { id: 'dd-strategy', label: 'Midas Ape', color: COLORS.lime, width: 2.4, values: strategy, visible: true, fill: true, fillOpacity: 0.18 },
          { id: 'dd-gold', label: 'XAUUSD', color: COLORS.gold, width: 2.0, values: gold, visible: true }
        ],
        formatY: (v) => (Math.abs(v) < 1e-9 ? '0%' : pct(v, 0, false)),
        formatTip: (v) => pct(v, 1, false),
        ariaLabel: 'Underwater drawdown chart for Midas Ape and XAUUSD'
      });
    };
    renderDrawdown();
  }

  /* ---------- Allocation chart ---------- */

  function initAllocation() {
    renderAllocation = function () {
      const container = $('#alloc-chart');
      const tooltip = $('#alloc-tooltip');
      const w = Math.max(300, Math.floor(container.clientWidth));
      const h = Math.max(230, Math.floor(container.clientHeight));
      const compact = w < 540;
      const m = { top: 16, right: compact ? 10 : 16, bottom: 30, left: compact ? 42 : 52 };
      const plotW = Math.max(10, w - m.left - m.right);
      const plotH = Math.max(10, h - m.top - m.bottom);
      const dates = S.dates;
      const n = dates.length;
      const gold = S.w_gold;
      const ape = S.w_ape;
      const cash = S.w_cash;
      const topApe = gold.map((v, i) => v + ape[i]);
      const x = (i) => m.left + (i / (n - 1)) * plotW;
      const y = (v) => m.top + plotH * (1 - v);

      tooltip.classList.remove('is-on');
      let svg = container.querySelector('svg.chart-svg');
      if (!svg) {
        svg = document.createElementNS(NS, 'svg');
        svg.setAttribute('class', 'chart-svg');
        container.insertBefore(svg, tooltip);
      }
      svg.setAttribute('viewBox', '0 0 ' + w + ' ' + h);
      svg.setAttribute('width', w);
      svg.setAttribute('height', h);
      svg.setAttribute('role', 'img');
      svg.setAttribute('aria-label', 'Stacked area chart of gold, ape and cash weights over time');

      function band(lower, upper, fill) {
        let d = '';
        for (let i = 0; i < n; i += 1) {
          d += (i === 0 ? 'M' : 'L') + x(i).toFixed(1) + ',' + y(upper[i]).toFixed(1) + ' ';
        }
        for (let i = n - 1; i >= 0; i -= 1) {
          d += 'L' + x(i).toFixed(1) + ',' + y(lower[i]).toFixed(1) + ' ';
        }
        return '<path d="' + d + 'Z" fill="' + fill + '"/>';
      }

      let html = '';
      html += '<rect x="' + m.left + '" y="' + m.top + '" width="' + plotW + '" height="' + plotH + '" fill="#0a1218"/>';
      [0, 0.25, 0.5, 0.75, 1].forEach((tick) => {
        const yy = y(tick);
        html += '<line class="' + (tick === 0 ? 'zero-line' : 'grid-line') + '" x1="' + m.left + '" x2="' + (w - m.right) +
          '" y1="' + yy.toFixed(1) + '" y2="' + yy.toFixed(1) + '"/>';
        html += '<text x="' + (m.left - 8) + '" y="' + (yy + 3.5).toFixed(1) + '" text-anchor="end">' +
          Math.round(tick * 100) + '%</text>';
      });

      const tickCount = compact ? 3 : 6;
      const seen = new Set();
      for (let k = 0; k < tickCount; k += 1) {
        const idx = Math.round((k * (n - 1)) / (tickCount - 1));
        if (seen.has(idx)) continue;
        seen.add(idx);
        const xx = x(idx);
        html += '<line class="grid-line" x1="' + xx.toFixed(1) + '" x2="' + xx.toFixed(1) + '" y1="' + m.top + '" y2="' + (m.top + plotH) + '" opacity="0.5"/>';
        const anchor = idx === 0 ? 'start' : (idx === n - 1 ? 'end' : 'middle');
        html += '<text x="' + xx.toFixed(1) + '" y="' + (h - 8) + '" text-anchor="' + anchor + '">' + monthYear(dates[idx]) + '</text>';
      }

      const zeros = gold.map(() => 0);
      const ones = gold.map(() => 1);
      html += band(zeros, gold, 'rgba(232,180,76,0.9)');
      html += band(gold, topApe, 'rgba(201,242,75,0.86)');
      html += band(topApe, ones, COLORS.cashArea);
      html += '<line class="crosshair" x1="0" x2="0" y1="' + m.top + '" y2="' + (m.top + plotH) + '" visibility="hidden"/>';
      html += '<rect class="hover-zone" x="' + m.left + '" y="' + m.top + '" width="' + plotW + '" height="' + plotH + '" fill="transparent"/>';
      svg.innerHTML = html;

      const cross = svg.querySelector('.crosshair');
      svg.style.cursor = 'crosshair';
      svg.onmousemove = function (ev) {
        const rect = svg.getBoundingClientRect();
        const px = ((ev.clientX - rect.left) / rect.width) * w;
        if (px < m.left - 3 || px > w - m.right + 3) {
          svg.onmouseleave();
          return;
        }
        const idx = clamp(Math.round(((px - m.left) / plotW) * (n - 1)), 0, n - 1);
        const xx = x(idx);
        cross.setAttribute('x1', xx);
        cross.setAttribute('x2', xx);
        cross.setAttribute('visibility', 'visible');
        tooltip.innerHTML = '<div class="tt-date">' + fmtDate(dates[idx]) + '</div>' +
          '<div class="tt-row"><span><i style="background:' + COLORS.gold + '"></i>Gold</span><strong>' + pct(gold[idx], 1, false) + '</strong></div>' +
          '<div class="tt-row"><span><i style="background:' + COLORS.lime + '"></i>Apes</span><strong>' + pct(ape[idx], 1, false) + '</strong></div>' +
          '<div class="tt-row"><span><i style="background:' + COLORS.cash + '"></i>Cash</span><strong>' + pct(cash[idx], 1, false) + '</strong></div>';
        tooltip.classList.add('is-on');
        const tw = tooltip.offsetWidth;
        const th = tooltip.offsetHeight;
        let left = xx + 14;
        if (left + tw > w - 4) left = xx - tw - 14;
        left = clamp(left, 4, Math.max(4, w - tw - 4));
        const py = ((ev.clientY - rect.top) / rect.height) * h;
        const top = clamp(py - th / 2, 4, Math.max(4, h - th - 4));
        tooltip.style.transform = 'translate(' + Math.round(left) + 'px,' + Math.round(top) + 'px)';
      };
      svg.onmouseleave = function () {
        cross.setAttribute('visibility', 'hidden');
        tooltip.classList.remove('is-on');
      };
    };
    renderAllocation();
  }

  /* ---------- Resize ---------- */

  function initResize() {
    const schedule = debounce(function () {
      if (renderGrowth) renderGrowth();
      if (renderDrawdown) renderDrawdown();
      if (renderAllocation) renderAllocation();
    }, 100);
    if ('ResizeObserver' in window) {
      const observer = new ResizeObserver(schedule);
      $$('.chart-box').forEach((box) => observer.observe(box));
    } else {
      window.addEventListener('resize', schedule);
    }
  }

  /* ---------- Start ---------- */

  function init() {
    initHeader();
    initTape();
    initCall();
    initRegimes();
    initScorecard();
    initHeat();
    initLab();
    initPapers();
    initGrowth();
    initDrawdown();
    initAllocation();
    initResize();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
