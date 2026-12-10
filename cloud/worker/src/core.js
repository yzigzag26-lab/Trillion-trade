// Pure scanner logic, a line-for-line port of scanner/indicators.py + setups.py + journal.resolve.
// No network here, so it can be tested with plain Node.

export const ROUND_TRIP_FEE = 0.002;
export const MAX_CANDLES = 48; // 4 hours of 5m candles
export const PULLBACK = "uptrend_pullback";
export const BOUNCE = "range_bounce";

export const DEFAULT_PARAMS = {
  pb_touch: 0.001, pb_rsi_lo: 40, pb_rsi_hi: 60, pb_target_r: 1.5, pb_stop_atr: 0.2,
  rb_rsi_max: 30, rb_stop_atr: 0.3, rb_target_frac: 1.0, min_rr: 1.2,
};

export function paramsWith(overrides) {
  const p = { ...DEFAULT_PARAMS };
  for (const [k, v] of Object.entries(overrides || {})) if (k in DEFAULT_PARAMS) p[k] = Number(v);
  return p;
}

// Binance kline rows -> columns
export function parseKlines(rows, nowMs) {
  const out = { open_time: [], open: [], high: [], low: [], close: [], volume: [], close_time: [] };
  for (const r of rows) {
    if (r[6] >= nowMs) continue; // candle still forming
    out.open_time.push(r[0]); out.open.push(+r[1]); out.high.push(+r[2]); out.low.push(+r[3]);
    out.close.push(+r[4]); out.volume.push(+r[5]); out.close_time.push(r[6]);
  }
  return out;
}

// pandas ewm(adjust=False, min_periods=minp); leading NaNs skipped
function ewm(x, alpha, minp) {
  const out = new Array(x.length).fill(NaN);
  let y = NaN, n = 0;
  for (let i = 0; i < x.length; i++) {
    const v = x[i];
    if (Number.isNaN(v)) { if (n >= minp) out[i] = y; continue; }
    y = n === 0 ? v : (1 - alpha) * y + alpha * v;
    n++;
    if (n >= minp) out[i] = y;
  }
  return out;
}
export const ema = (x, n) => ewm(x, 2 / (n + 1), n);

export function rsi(close, n = 14) {
  const up = [NaN], dn = [NaN];
  for (let i = 1; i < close.length; i++) {
    const d = close[i] - close[i - 1];
    up.push(Math.max(d, 0)); dn.push(Math.max(-d, 0));
  }
  const u = ewm(up, 1 / n, n), w = ewm(dn, 1 / n, n);
  return u.map((a, i) => (Number.isNaN(a) || Number.isNaN(w[i]) ? NaN : w[i] === 0 ? 100 : 100 - 100 / (1 + a / w[i])));
}

function trueRange(c) {
  return c.high.map((h, i) => {
    const l = c.low[i];
    if (i === 0) return h - l;
    const pc = c.close[i - 1];
    return Math.max(h - l, Math.abs(h - pc), Math.abs(l - pc));
  });
}
export const atr = (c, n = 14) => ewm(trueRange(c), 1 / n, n);

export function adx(c, n = 14) {
  const pdm = [0], mdm = [0];
  for (let i = 1; i < c.high.length; i++) {
    const up = c.high[i] - c.high[i - 1], dn = c.low[i - 1] - c.low[i];
    pdm.push(up > dn && up > 0 ? up : 0); mdm.push(dn > up && dn > 0 ? dn : 0);
  }
  const a = atr(c, n), p = ewm(pdm, 1 / n, n), m = ewm(mdm, 1 / n, n);
  const dx = a.map((av, i) => {
    const pdi = (100 * p[i]) / av, mdi = (100 * m[i]) / av, s = pdi + mdi;
    return Number.isNaN(pdi) || Number.isNaN(mdi) || s === 0 ? NaN : (100 * Math.abs(pdi - mdi)) / s;
  });
  return ewm(dx, 1 / n, n);
}

function rollMean(x, n) {
  const out = new Array(x.length).fill(NaN);
  let s = 0;
  for (let i = 0; i < x.length; i++) {
    s += x[i]; if (i >= n) s -= x[i - n];
    if (i >= n - 1) out[i] = s / n;
  }
  return out;
}
function rollStd(x, n, mean) {
  return x.map((_, i) => {
    if (i < n - 1) return NaN;
    let v = 0; for (let j = i - n + 1; j <= i; j++) v += (x[j] - mean[i]) ** 2;
    return Math.sqrt(v / n);
  });
}

export function add5m(c) {
  const mid = rollMean(c.close, 20), sd = rollStd(c.close, 20, mid);
  return { ...c, ema20: ema(c.close, 20), ema50: ema(c.close, 50), rsi: rsi(c.close, 14), atr: atr(c, 14),
    bb_lo: mid.map((m, i) => m - 2 * sd[i]), bb_mid: mid, vol_sma: rollMean(c.volume, 20) };
}
export function add15m(c) {
  return { ...c, ema50: ema(c.close, 50), ema200: ema(c.close, 200), adx: adx(c, 14) };
}

export function classifyRegime(e50, e200, a) {
  if (![e50, e200, a].every(Number.isFinite) || a < 0) return "unknown";
  if (a > 25) return e50 > e200 ? "trend_up" : e50 < e200 ? "trend_down" : "transition";
  if (a < 20) return "range";
  return "transition";
}

// Regime from the last 15m candle fully closed before the 5m candle closed (no lookahead)
export function regimeAt(d15, ts) {
  for (let j = d15.close_time.length - 1; j >= 0; j--) {
    if (d15.close_time[j] < ts) return { regime: classifyRegime(d15.ema50[j], d15.ema200[j], d15.adx[j]), adx: d15.adx[j] };
  }
  return { regime: "unknown", adx: NaN };
}

function score(regime, adx15, volOk, rewardPct) {
  let pts = 0; const why = [];
  if ((regime === "trend_up" && adx15 > 30) || (regime === "range" && adx15 < 15)) { pts++; why.push("strong mood"); }
  if (volOk) { pts++; why.push("volume up"); }
  if (rewardPct >= 3 * ROUND_TRIP_FEE) { pts++; why.push("room after fees"); }
  return [pts, why];
}

// Check the last closed 5m candle. Returns a signal object or null.
export function check(symbol, d5, d15, params) {
  const P = paramsWith(params);
  const i = d5.close.length - 1;
  if (i < 60) return null;
  const need = ["ema20", "ema50", "rsi", "atr", "bb_lo", "bb_mid", "vol_sma"];
  if (!need.every((k) => Number.isFinite(d5[k][i]))) return null;
  const { regime, adx: adx15 } = regimeAt(d15, d5.close_time[i] + 1);
  const o = d5.open[i], c = d5.close[i], lo = d5.low[i], pLo = d5.low[i - 1], pC = d5.close[i - 1];
  const r = d5.rsi[i], pR = d5.rsi[i - 1], green = c > o;

  let setup = null;
  if (regime === "trend_up" && d5.ema20[i] > d5.ema50[i] && Math.min(lo, pLo) <= d5.ema20[i] * (1 + P.pb_touch) &&
      c > d5.ema20[i] && green && r >= P.pb_rsi_lo && r <= P.pb_rsi_hi && r > pR) setup = PULLBACK;
  else if (regime === "range" && (pLo <= d5.bb_lo[i - 1] || pC <= d5.bb_lo[i - 1]) && pR < P.rb_rsi_max && green && c > pC) setup = BOUNCE;
  if (!setup) return null;

  const a = d5.atr[i], swingLo = Math.min(...d5.low.slice(Math.max(0, i - 2), i + 1));
  let stop, target;
  if (setup === PULLBACK) {
    stop = Math.min(swingLo - P.pb_stop_atr * a, c - 0.5 * a);
    target = c + P.pb_target_r * (c - stop);
  } else {
    stop = Math.min(swingLo - P.rb_stop_atr * a, c - 0.5 * a);
    target = c + P.rb_target_frac * (d5.bb_mid[i] - c);
  }
  if (!(stop < c && c < target)) return null;
  if ((target - c) / (c - stop) < P.min_rr) return null;
  const rewardPct = (target - c) / c;
  if (rewardPct <= ROUND_TRIP_FEE) return null;
  const volOk = d5.volume[i] > 1.2 * d5.vol_sma[i];
  const [sc, why] = score(regime, adx15, volOk, rewardPct);
  return { symbol, setup, regime, candle_time: d5.open_time[i], entry: c, stop, target, score: sc, reasons: why.join(", ") };
}

export const pnlAfterFees = (entry, exit) => (exit - entry) / entry - ROUND_TRIP_FEE;

// Walk 5m candles after the signal candle. Stop wins a tie. null = still open.
export function resolve(sig, c) {
  let k = 0;
  for (let j = 0; j < c.open_time.length; j++) {
    if (c.open_time[j] <= sig.candle_time) continue;
    if (k >= MAX_CANDLES) return { status: "expired", exit_price: c.close[j - 1], closed_time: c.close_time[j - 1] };
    if (c.low[j] <= sig.stop) return { status: "loss", exit_price: sig.stop, closed_time: c.close_time[j] };
    if (c.high[j] >= sig.target) return { status: "win", exit_price: sig.target, closed_time: c.close_time[j] };
    k++;
  }
  if (k >= MAX_CANDLES) {
    // exactly 48 candles seen and none hit: expire at the 48th close
    let seen = 0;
    for (let j = 0; j < c.open_time.length; j++) {
      if (c.open_time[j] <= sig.candle_time) continue;
      if (++seen === MAX_CANDLES) return { status: "expired", exit_price: c.close[j], closed_time: c.close_time[j] };
    }
  }
  return null;
}

export function isAllowed(state, symbol, setup, sc) {
  const b = state.blocked || [];
  if (b.includes(`${setup}:${symbol}`) || b.includes(`${setup}:*`)) return false;
  return sc >= Number((state.min_score || {})[setup] || 0);
}

// ---- messages (all times WAT, UTC+1) ----
const WAT_MS = 3600_000;
function wat(ms, withDate = false) {
  const d = new Date(ms + WAT_MS), p = (n) => String(n).padStart(2, "0");
  const hm = `${p(d.getUTCHours())}:${p(d.getUTCMinutes())} WAT`;
  if (!withDate) return hm;
  return `${d.getUTCFullYear()}-${p(d.getUTCMonth() + 1)}-${p(d.getUTCDate())} ${hm}`;
}
function dayTag(ms) {
  const d = new Date(ms + WAT_MS);
  return `${d.getUTCDate()} ${["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"][d.getUTCMonth()]}`;
}
export function fmtPrice(x) {
  const f = (n) => x.toLocaleString("en-US", { minimumFractionDigits: n, maximumFractionDigits: n });
  return x >= 100 ? f(2) : x >= 1 ? f(4) : x.toFixed(6);
}
const NAME = { [PULLBACK]: "Uptrend pullback", [BOUNCE]: "Range bounce" };

export const esc = (t) => String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const row = (k, v, x = "") => `${k.padEnd(8)}${String(v).padStart(12)}${x ? "  " + x : ""}`;
const VERDICT = { STRONG: "🟢", OK: "🟡", CAUTION: "🟠" };

// AI text like "CAUTION - trend: ... news: ... watch: ..." -> tidy block. Anything else shown as is.
export function formatAi(ai) {
  if (!ai) return "";
  const m = ai.match(/^\s*(STRONG|OK|CAUTION)\b\W*trend:\s*(.*?)\s*news:\s*(.*?)\s*watch:\s*(.*?)\s*$/is);
  if (!m) return `🤖 <b>AI read</b>\n<blockquote>${esc(ai)}</blockquote>`;
  const cap = (t) => esc(t.replace(/[.\s]+$/, "")).replace(/^./, (c) => c.toUpperCase());
  const v = m[1].toUpperCase();
  return [`🤖 <b>AI read · ${v}</b> ${VERDICT[v]}`,
    `<blockquote>📈 <b>Trend:</b> ${cap(m[2])}\n📰 <b>News:</b> ${cap(m[3])}\n👀 <b>Watch:</b> ${cap(m[4])}</blockquote>`].join("\n");
}

// Telegram HTML. Numbers sit in a monospace block so they line up.
export function formatAlert(s, balance, ai = "") {
  const riskAmt = balance * 0.01;
  const notional = Math.min((riskAmt / (s.entry - s.stop)) * s.entry, balance);
  const start = s.candle_time + 300_000;
  const exitBy = start + MAX_CANDLES * 300_000;
  const pct = (a, b) => { const v = ((a - b) / b) * 100; return `${v >= 0 ? "+" : ""}${v.toFixed(2)}%`; };
  const rr = ((s.target - s.entry) / (s.entry - s.stop)).toFixed(1);
  const table = [
    row("Entry", fmtPrice(s.entry)),
    row("Stop", fmtPrice(s.stop), pct(s.stop, s.entry)),
    row("Target", fmtPrice(s.target), pct(s.target, s.entry)),
    row("R:R", `1 : ${rr}`),
    row("Score", `${s.score} / 3`),
    row("Mood", `${s.regime} 15m`),
    "",
    row("Risk", `${riskAmt.toFixed(2)} USDT`),
    row("Size", `${notional.toFixed(2)} USDT`),
  ].join("\n");
  return [
    `🔔 <b>${esc(s.symbol.replace(/USDT$/, "/USDT"))}</b> · ${esc(NAME[s.setup])}`,
    `<i>Paper signal · not advice · 1% risk on ${balance} USDT</i>`,
    "",
    `<pre>${esc(table)}</pre>`,
    `⏱ Enter by <b>${wat(start + 10 * 60_000)}</b>`,
    `⌛ No hit? Sell by <b>${wat(exitBy)}</b> (${dayTag(exitBy)})`,
    `✅ ${esc(s.reasons || "basic setup only")}`,
    ...(ai ? ["", formatAi(ai)] : []),
    "",
    `<i>${wat(start, true)}</i>`,
  ].join("\n");
}

export function formatExit(s) {
  const what = { win: "🎯 TARGET HIT", loss: "🛑 STOP HIT", expired: "⌛ TIME UP, sell now" }[s.status] || esc(s.status);
  const pnl = `${s.pnl_pct >= 0 ? "+" : ""}${(s.pnl_pct * 100).toFixed(2)}%`;
  const table = [row("Entry", fmtPrice(s.entry)), row("Exit", fmtPrice(s.exit_price)), row("Result", pnl, "after fees")].join("\n");
  return [`<b>${what}</b>`, `${esc(s.symbol.replace(/USDT$/, "/USDT"))} · ${esc(NAME[s.setup])}`, "", `<pre>${esc(table)}</pre>`,
    `<i>${wat(s.closed_time + 1, true)}</i>`].join("\n");
}
