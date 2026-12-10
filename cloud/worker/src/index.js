// Cloudflare Worker: runs every minute on a Cron Trigger (free plan).
// Data: Binance public feed (data-api.binance.vision), OKX public candles as fallback.
// Signal only. It never connects to an exchange account and never places orders.
//
// Secrets (set with `npx wrangler secret put NAME`):
//   SUPABASE_URL, SUPABASE_SERVICE_KEY, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
// Vars (wrangler.toml): PAIRS, BALANCE, MIN_SCORE

import { parseKlines, add5m, add15m, check, resolve, pnlAfterFees, isAllowed, formatAlert, formatExit } from "./core.js";

const BINANCE = "https://data-api.binance.vision/api/v3/klines";
const OKX = "https://www.okx.com/api/v5/market/candles";
const MS = { "5m": 300_000, "15m": 900_000 };

async function binanceKlines(symbol, interval, limit) {
  const r = await fetch(`${BINANCE}?symbol=${symbol}&interval=${interval}&limit=${limit}`);
  if (!r.ok) throw new Error(`binance ${r.status}`);
  return r.json();
}

// OKX fallback. Returns rows in Binance kline shape [openTime, o, h, l, c, vol, closeTime].
// OKX gives newest first, max 300 per call, so page back with `after`.
export const okxSymbol = (s) => s.replace(/USDT$/, "-USDT");
export async function okxKlines(symbol, interval, limit) {
  const rows = [];
  let after = "";
  while (rows.length < limit) {
    const n = Math.min(300, limit - rows.length);
    const r = await fetch(`${OKX}?instId=${okxSymbol(symbol)}&bar=${interval}&limit=${n}${after ? `&after=${after}` : ""}`);
    if (!r.ok) throw new Error(`okx ${r.status}`);
    const j = await r.json();
    if (j.code !== "0") throw new Error(`okx ${j.code} ${j.msg}`);
    if (!j.data.length) break;
    rows.push(...j.data);
    after = j.data[j.data.length - 1][0];
    if (j.data.length < n) break;
  }
  if (!rows.length) throw new Error("okx empty");
  return rows.reverse().map((c) => [+c[0], c[1], c[2], c[3], c[4], c[5], +c[0] + MS[interval] - 1]);
}

// Binance first, OKX if Binance fails. `src` records which one answered.
async function klines(symbol, interval, limit, src = {}) {
  try { const k = await binanceKlines(symbol, interval, limit); src.binance = (src.binance || 0) + 1; return k; }
  catch (e) {
    console.log(`${symbol} ${interval} ${e.message}, trying OKX`);
    const k = await okxKlines(symbol, interval, limit); src.okx = (src.okx || 0) + 1; return k;
  }
}

function db(env) {
  const base = `${env.SUPABASE_URL}/rest/v1`;
  const h = { apikey: env.SUPABASE_SERVICE_KEY, Authorization: `Bearer ${env.SUPABASE_SERVICE_KEY}`, "Content-Type": "application/json" };
  const call = async (path, init = {}) => {
    const r = await fetch(`${base}${path}`, { ...init, headers: { ...h, ...(init.headers || {}) } });
    if (!r.ok) throw new Error(`supabase ${r.status} ${await r.text()}`);
    const t = await r.text();
    return t ? JSON.parse(t) : null;
  };
  return {
    state: async () => (await call("/scanner_state?id=eq.1&select=params,blocked,min_score"))[0] || {},
    open: () => call("/scanner_signals?status=eq.open&select=id,symbol,setup,candle_time,entry,stop,target,sent"),
    close: (id, v) => call(`/scanner_signals?id=eq.${id}`, { method: "PATCH", body: JSON.stringify(v) }),
    insert: (row) => call("/scanner_signals?on_conflict=symbol,setup,candle_time", {
      method: "POST", body: JSON.stringify(row), headers: { Prefer: "resolution=ignore-duplicates,return=representation" } }),
    learn: () => call("/rpc/scanner_learn", { method: "POST", body: "{}" }),
  };
}

async function telegram(env, text) {
  if (!env.TELEGRAM_BOT_TOKEN || !env.TELEGRAM_CHAT_ID) { console.log(text); return; }
  await fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/sendMessage`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ chat_id: env.TELEGRAM_CHAT_ID, text }),
  });
}

export const allPairs = (env) => (env.PAIRS || "BTCUSDT,ETHUSDT,SOLUSDT,BNBUSDT,XRPUSDT").split(",");

// Free plan = 10 ms CPU per run, so the cron fires every minute and each run scans ONE pair:
// minute 0 -> pair 1, minute 1 -> pair 2 ... Every pair is still checked once per 5m candle,
// at most 4 minutes after the candle closes.
export const pairForMinute = (env, ms) => {
  const p = allPairs(env);
  return [p[Math.floor(ms / 60_000) % 5 % p.length]].filter((_, i) => Math.floor(ms / 60_000) % 5 < p.length);
};

export async function scan(env, pairs = allPairs(env)) {
  const balance = Number(env.BALANCE || 100), minScore = Number(env.MIN_SCORE || 1);
  const D = db(env), now = Date.now();

  // 1. data: all pairs in parallel (10 requests)
  const src = {}, failed = [];
  const raw = await Promise.all(pairs.map(async (sym) => {
    try { return [sym, await klines(sym, "5m", 300, src), await klines(sym, "15m", 600, src)]; }
    catch (e) { console.log(`${sym} data error ${e.message}`); failed.push(sym); return [sym, null, null]; }
  }));
  // Both feeds down: warn on Telegram, at most once an hour (first 5 minutes of each hour).
  if (failed.length && new Date(now).getUTCMinutes() < 5)
    await telegram(env, `DATA DOWN: Binance and OKX both failed for ${failed.join(", ")}. No signals until data is back.`);
  const [state, allOpen] = await Promise.all([D.state(), D.open()]);
  const openRows = allOpen.filter((s) => pairs.includes(s.symbol));

  const c5 = {};
  for (const [sym, r5, r15] of raw) if (r5) c5[sym] = [parseKlines(r5, now), parseKlines(r15, now)];

  // 2. close open signals using the candles already fetched (4h expiry < 25h of 5m data)
  const out = [];
  let closedAny = false;
  const stillOpen = new Set();
  for (const s of openRows) {
    if (!c5[s.symbol]) { stillOpen.add(`${s.symbol}:${s.setup}`); continue; }
    const res = resolve(s, c5[s.symbol][0]);
    if (!res) { stillOpen.add(`${s.symbol}:${s.setup}`); continue; }
    const pnl = pnlAfterFees(s.entry, res.exit_price);
    await D.close(s.id, { ...res, pnl_pct: pnl });
    closedAny = true;
    if (s.sent) out.push(formatExit({ ...s, ...res, pnl_pct: pnl }));
  }
  if (closedAny) for (const r of (await D.learn()) || []) out.push(`Bot learned: ${r.scanner_learn ?? r}`);

  // 3. new signals
  let sent = 0;
  for (const sym of pairs) {
    if (!c5[sym]) continue;
    const s = check(sym, add5m(c5[sym][0]), add15m(c5[sym][1]), state.params);
    if (!s || stillOpen.has(`${sym}:${s.setup}`)) continue;
    const ok = s.score >= minScore && isAllowed(state, sym, s.setup, s.score);
    const ins = await D.insert({ ...s, sent: ok });
    if (ins && ins.length && ok) { out.push(formatAlert(s, balance)); sent++; }
  }
  for (const m of out) await telegram(env, m);
  return { sent, closed: closedAny, pairs: Object.keys(c5).length, src };
}

export default {
  async scheduled(event, env, ctx) {
    const pairs = pairForMinute(env, event.scheduledTime);
    if (!pairs.length) return;
    ctx.waitUntil(scan(env, pairs).catch((e) => console.log(`scan failed: ${e.message}`)));
  },
  // GET /health -> checks Binance and OKX from Cloudflare (no secrets needed)
  async fetch(req, env) {
    const url = new URL(req.url);
    if (url.pathname === "/health") {
      const probe = async (f) => { try { const r = await f("BTCUSDT", "5m", 2); return { ok: true, last_close: r[r.length - 1][4] }; } catch (e) { return { ok: false, error: e.message }; } };
      const [binance, okx] = await Promise.all([probe(binanceKlines), probe(okxKlines)]);
      const ok = binance.ok || okx.ok;
      return Response.json({ ok, using: binance.ok ? "binance" : okx.ok ? "okx" : "none", binance, okx }, { status: ok ? 200 : 502 });
    }
    return new Response("Signal scanner. Signal only, no orders.", { status: 200 });
  },
};
