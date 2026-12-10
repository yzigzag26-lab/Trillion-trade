// Cloudflare Worker: runs every minute on a Cron Trigger (free plan).
// Data: Binance public feed first, then MEXC, then OKX (all public, no keys).
// Signal only. It never connects to an exchange account and never places orders.
//
// Secrets (set with `npx wrangler secret put NAME`):
//   SUPABASE_URL, SUPABASE_SERVICE_KEY, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
// Vars (wrangler.toml): PAIRS, BALANCE, MIN_SCORE

import { parseKlines, add5m, add15m, check, resolve, pnlAfterFees, isAllowed, formatAlert, formatExit, fmtPrice } from "./core.js";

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

// MEXC public klines: same row format as Binance, max 500 per call, closeTime = next open.
const MEXC = "https://api.mexc.com/api/v3/klines";
export async function mexcKlines(symbol, interval, limit) {
  // MEXC ignores endTime unless startTime is also set, so ask for explicit windows, newest first.
  const step = MS[interval], now = Date.now();
  let rows = [], end = Math.floor(now / step) * step + step - 1;   // covers the forming candle
  while (rows.length < limit) {
    const n = Math.min(500, limit - rows.length), start = end - n * step + 1;
    const r = await fetch(`${MEXC}?symbol=${symbol}&interval=${interval}&startTime=${start}&endTime=${end}&limit=500`);
    if (!r.ok) throw new Error(`mexc ${r.status}`);
    const j = await r.json();
    if (!Array.isArray(j) || !j.length) break;
    rows = j.filter((c) => !rows.length || c[0] < rows[0][0]).concat(rows);
    end = start - 1;
    if (j.length < n - 1) break;
  }
  if (!rows.length) throw new Error("mexc empty");
  return rows.slice(-limit).map((c) => [+c[0], c[1], c[2], c[3], c[4], c[5], +c[0] + MS[interval] - 1]);
}

// Feeds in order. From Cloudflare (2026-12-10 probe) Binance answers 403/451 and OKX 429,
// MEXC answers 200, so MEXC usually does the work. `src` records which feed answered.
export const FEEDS = [["binance", binanceKlines], ["mexc", mexcKlines], ["okx", okxKlines]];
async function klines(symbol, interval, limit, src = {}) {
  let last;
  for (const [name, f] of FEEDS) {
    try { const k = await f(symbol, interval, limit); src[name] = (src[name] || 0) + 1; return k; }
    catch (e) { last = e; console.log(`${symbol} ${interval} ${e.message}`); }
  }
  throw last;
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
    record: async (setup, symbol) => {
      const rows = await call(`/scanner_signals?setup=eq.${setup}&status=neq.open&pnl_pct=not.is.null&select=symbol,status,pnl_pct&order=candle_time.desc&limit=50`);
      const sum = (r) => r.length ? { closed: r.length, wins: r.filter((x) => x.status === "win").length,
        avg_pnl_pct: +(r.reduce((a, x) => a + x.pnl_pct, 0) / r.length * 100).toFixed(2) } : { closed: 0 };
      return { this_setup_all_pairs: sum(rows), this_setup_this_pair: sum(rows.filter((x) => x.symbol === symbol)) };
    },
  };
}

// Phone push via ntfy (optional; only when NTFY_TOPIC is set). Never blocks Telegram.
export async function ntfy(env, title, body, priority = "high", tags = "bell") {
  if (!env.NTFY_TOPIC) return;
  try {
    await withTimeout(fetch(`https://ntfy.sh/${env.NTFY_TOPIC}`, { method: "POST", body,
      headers: { Title: title, Priority: priority, Tags: tags } }), 4000);
  } catch (e) { console.log(`ntfy skipped: ${e.message}`); }
}

async function telegram(env, text, html = false) {
  if (!env.TELEGRAM_BOT_TOKEN || !env.TELEGRAM_CHAT_ID) { console.log(text); return; }
  const r = await fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/sendMessage`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ chat_id: env.TELEGRAM_CHAT_ID, text, ...(html ? { parse_mode: "HTML", link_preview_options: { is_disabled: true } } : {}) }),
  });
  if (!r.ok) {
    const why = await r.text();
    console.log(`telegram ${r.status} ${why.slice(0, 200)}`);
    if (html) return telegram(env, text.replace(/<[^>]+>/g, "").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&"));
  }
  return r.status;
}

// AI read: a short second opinion from Cloudflare Workers AI (free daily allowance, no key).
// It never changes the signal; if it fails or is slow, the alert goes out without it.
export const AI_MODEL = "@cf/meta/llama-3.3-70b-instruct-fp8-fast";
export function aiContext(s, d5, d15) {
  const n = d5.close.length - 1, m = d15.close.length - 1, pct = (a, b) => (((a - b) / b) * 100).toFixed(2);
  return {
    pair: s.symbol, setup: s.setup, regime_15m: s.regime, score: s.score, reasons: s.reasons,
    entry: s.entry, stop: s.stop, target: s.target,
    change_1h_pct: pct(d5.close[n], d5.close[n - 12]), change_4h_pct: pct(d5.close[n], d5.close[n - 48]),
    change_24h_pct: pct(d5.close[n], d5.close[Math.max(0, n - 288)]),
    rsi_5m: +d5.rsi[n].toFixed(1), adx_15m: +d15.adx[m].toFixed(1),
    volume_vs_avg: +(d5.volume[n] / d5.vol_sma[n]).toFixed(2),
    above_ema200_15m: d15.close[m] > d15.ema200[m],
    replay_note: "30-day replay of this setup lost about 0.2% per trade after fees",
  };
}
// Headlines: Cointelegraph RSS, cached 15 min per Worker instance. Coin-specific plus market-moving words.
const NEWS_URL = "https://cointelegraph.com/rss";
const COIN_WORDS = { BTC: "bitcoin|btc", ETH: "ethereum|ether|eth", SOL: "solana|sol", BNB: "bnb|binance", XRP: "xrp|ripple" };
const MARKET_WORDS = "fed|rate|sec|etf|hack|exploit|crash|liquidat|tariff|inflation|cpi|ban|lawsuit";
let newsCache = { at: 0, items: [] };
export function parseRss(xml) {
  return [...xml.matchAll(/<item>([\s\S]*?)<\/item>/g)].map(([, it]) => ({
    title: (it.match(/<title>(?:<!\[CDATA\[)?([\s\S]*?)(?:\]\]>)?<\/title>/) || [])[1]?.trim() || "",
    at: Date.parse((it.match(/<pubDate>([^<]*)/) || [])[1] || ""),
  })).filter((x) => x.title && Number.isFinite(x.at));
}
export async function headlines(symbol, now = Date.now()) {
  try {
    if (now - newsCache.at > 15 * 60_000) {
      const r = await withTimeout(fetch(NEWS_URL, { headers: { "user-agent": "signal-scanner" } }), 4000);
      if (r.ok) newsCache = { at: now, items: parseRss(await r.text()) };
    }
  } catch (e) { console.log(`news skipped: ${e.message}`); }
  const coin = new RegExp(`\\b(${COIN_WORDS[symbol.replace(/USDT$/, "")] || symbol})\\b`, "i");
  const market = new RegExp(`\\b(${MARKET_WORDS})`, "i");
  const recent = newsCache.items.filter((x) => now - x.at < 6 * 3600_000);
  const pick = recent.filter((x) => coin.test(x.title)).concat(recent.filter((x) => !coin.test(x.title) && market.test(x.title)));
  return pick.slice(0, 4).map((x) => `${Math.round((now - x.at) / 60000)}m ago: ${x.title}`);
}

// ---- live market context (whole market, at alert time; cached 5 min) ----
const MAJORS = ["BTC", "ETH", "BNB", "XRP", "SOL", "DOGE", "ADA", "TRX", "LINK", "AVAX"];
let mktCache = { at: 0, v: null };
const getJson = async (u, ms = 4000) => { const r = await withTimeout(fetch(u, { headers: { "user-agent": "signal-scanner" } }), ms); if (!r.ok) throw new Error(`${r.status}`); return r.json(); };
export async function marketContext(symbol, now = Date.now()) {
  const out = {};
  try {
    if (now - mktCache.at > 5 * 60_000 || !mktCache.v) {
      const t = await Promise.all(MAJORS.map((c) => getJson(`https://api.mexc.com/api/v3/ticker/24hr?symbol=${c}USDT`).catch(() => null)));
      const ch = Object.fromEntries(t.filter(Boolean).map((x) => [x.symbol.replace(/USDT$/, ""), +x.priceChangePercent * 100]));
      const v = {};
      const vals = Object.values(ch);
      if (vals.length >= 5) {
        v.top_coins_red_24h = `${vals.filter((x) => x < 0).length} of ${vals.length}`;
        v.top_coins_avg_change_24h_pct = +(vals.reduce((a, b) => a + b, 0) / vals.length).toFixed(2);
        if (ch.BTC !== undefined) v.btc_change_24h_pct = +ch.BTC.toFixed(2);
      }
      try {
        const g = (await getJson("https://api.coingecko.com/api/v3/global", 3000)).data;
        v.total_market_cap_change_24h_pct = +g.market_cap_change_percentage_24h_usd.toFixed(2);
        v.btc_dominance_pct = +g.market_cap_percentage.btc.toFixed(1);
      } catch { /* optional source, often rate-limited */ }
      if (Object.keys(v).length) mktCache = { at: now, v };
    }
    if (mktCache.v) Object.assign(out, mktCache.v);
  } catch (e) { console.log(`market ctx skipped: ${e.message}`); }
  try {
    const k = await getJson(`https://api.mexc.com/api/v3/klines?symbol=${symbol}&interval=1d&limit=8`);
    if (k.length >= 8) out.coin_change_7d_pct = +(((+k[7][4] - +k[0][4]) / +k[0][4]) * 100).toFixed(2);
  } catch { /* skip */ }
  return out;
}

const AI_SYSTEM = [
  "You are the final reviewer inside a rule-based crypto signal bot. The rules already found this long setup; you only judge it from the data given.",
  "Data: the bot's own trend numbers (1h, 4h, 24h change, 15m regime, ADX, RSI, volume vs average, EMA200 side), its own past results for this setup, live whole-market context (how many top coins are red, average and BTC 24h change, total market cap change, BTC dominance, this coin's 7-day move), and recent headlines.",
  "Reply in exactly this form, under 45 words, plain English for a beginner:",
  "<STRONG|OK|CAUTION> - trend: <coin and whole market, one short clause>. news: <one short clause, or 'nothing big'>. watch: <one thing>.",
  "CAUTION if the 4h or 24h trend fights the trade, most top coins are falling hard, past results for this setup are losing, or a headline is a clear risk. Never invent numbers or news. No promises.",
].join(" ");
export const GROQ_MODEL = "openai/gpt-oss-120b";
const withTimeout = (p, ms) => Promise.race([p, new Promise((_, no) => setTimeout(() => no(new Error("ai timeout")), ms))]);

async function groqRead(env, messages) {
  const r = await withTimeout(fetch("https://api.groq.com/openai/v1/chat/completions", {
    method: "POST",
    headers: { authorization: `Bearer ${env.GROQ_API_KEY}`, "content-type": "application/json" },
    body: JSON.stringify({ model: GROQ_MODEL, messages, max_tokens: 300, temperature: 0.2, reasoning_effort: "low" }),
  }), 8000);
  if (!r.ok) throw new Error(`groq ${r.status} ${(await r.text()).slice(0, 120)}`);
  return (await r.json())?.choices?.[0]?.message?.content;
}
async function cfRead(env, messages) {
  const r = await withTimeout(env.AI.run(AI_MODEL, { messages, max_tokens: 90, temperature: 0.2 }), 8000);
  return r?.response ?? r?.choices?.[0]?.message?.content;
}

// Groq first (owner's key), Cloudflare Workers AI as backup. Never blocks the alert.
export async function aiRead(env, ctx) {
  const messages = [{ role: "system", content: AI_SYSTEM }, { role: "user", content: JSON.stringify(ctx) }];
  const tries = [];
  if (env.GROQ_API_KEY) tries.push(["groq", groqRead]);
  if (env.AI) tries.push(["workers-ai", cfRead]);
  for (const [name, f] of tries) {
    try {
      const t = String((await f(env, messages)) ?? "").trim();
      if (t) return t.slice(0, 400);
    } catch (e) { console.log(`ai read ${name} skipped: ${e.message}`); }
  }
  return "";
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
    await telegram(env, `DATA DOWN: Binance, MEXC and OKX all failed for ${failed.join(", ")}. No signals until data is back.`);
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
    if (s.sent) out.push({ html: formatExit({ ...s, ...res, pnl_pct: pnl }),
      push: [`${s.symbol} ${{ win: "target hit", loss: "stop hit", expired: "time up, sell now" }[res.status] || res.status}`,
        `${pnl >= 0 ? "+" : ""}${(pnl * 100).toFixed(2)}% after fees. Check Telegram.`, res.status === "expired" ? "high" : "default", "checkered_flag"] });
  }
  if (closedAny) for (const r of (await D.learn()) || []) out.push(`Bot learned: ${r.scanner_learn ?? r}`);

  // 3. new signals
  let sent = 0;
  for (const sym of pairs) {
    if (!c5[sym]) continue;
    const d5 = add5m(c5[sym][0]), d15 = add15m(c5[sym][1]);
    const s = check(sym, d5, d15, state.params);
    if (!s || stillOpen.has(`${sym}:${s.setup}`)) continue;
    const ok = s.score >= minScore && isAllowed(state, sym, s.setup, s.score);
    const ins = await D.insert({ ...s, sent: ok });
    if (ins && ins.length && ok) {
      const ctx = aiContext(s, d5, d15);
      const [rec, news, mkt] = await Promise.all([D.record(s.setup, sym).catch(() => null), headlines(sym), marketContext(sym)]);
      if (rec) ctx.bot_track_record = rec;
      if (Object.keys(mkt).length) ctx.market_now = mkt;
      ctx.headlines_last_6h = news.length ? news : ["none matched"];
      const ai = await aiRead(env, ctx);
      const verdict = (ai.match(/^\s*(STRONG|OK|CAUTION)\b/i) || [])[1];
      out.push({ html: formatAlert(s, balance, ai),
        push: [`Signal: ${s.symbol} ${s.setup.replace("_", " ")}${verdict ? ` (AI: ${verdict.toUpperCase()})` : ""}`,
          `Entry ~${fmtPrice(s.entry)}, stop ${fmtPrice(s.stop)}, target ${fmtPrice(s.target)}. Enter within 10 min. Check Telegram.`, "high", "rotating_light"] });
      sent++;
    }
  }
  for (const m of out) {
    await (m.html ? telegram(env, m.html, true) : telegram(env, m));
    if (m.push) await ntfy(env, ...m.push);
  }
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
      const feeds = Object.fromEntries(await Promise.all(FEEDS.map(async ([n, f]) => [n, await probe(f)])));
      const using = FEEDS.map(([n]) => n).find((n) => feeds[n].ok) || "none";
      return Response.json({ ok: using !== "none", using, ...feeds }, { status: using !== "none" ? 200 : 502 });
    }
    if (url.pathname === "/preview" && env.PREVIEW_KEY && url.searchParams.get("k") === env.PREVIEW_KEY) {
      const t = Date.now() - (Date.now() % 300_000) - 300_000, e = 47413.9;
      const s = { symbol: "BTCUSDT", setup: "range_bounce", regime: "range", score: 2, reasons: "volume up, room after fees",
        candle_time: t, entry: e, stop: +(e * 0.994).toFixed(2), target: +(e * 1.009).toFixed(2) };
      const ai = "CAUTION - trend: 4h and 24h down, against the bounce. news: inflation data pressuring Bitcoin. watch: volume, a break below the stop.";
      const st = [await telegram(env, "PREVIEW, not a real signal", false),
        await telegram(env, formatAlert(s, Number(env.BALANCE || 3), ai), true),
        await telegram(env, formatExit({ ...s, status: "win", exit_price: s.target, pnl_pct: 0.007, closed_time: t + 3600_000 }), true)];
      await ntfy(env, "PREVIEW signal: BTCUSDT range bounce (AI: CAUTION)", "Test alert. If you see this, push works.", "high", "rotating_light");
      return Response.json(st);
    }
    if (url.pathname === "/probe") {
      const urls = {
        binance_vision: "https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=5m&limit=2",
        binance_api: "https://api.binance.com/api/v3/klines?symbol=BTCUSDT&interval=5m&limit=2",
        okx: "https://www.okx.com/api/v5/market/candles?instId=BTC-USDT&bar=5m&limit=2",
        mexc: "https://api.mexc.com/api/v3/klines?symbol=BNBUSDT&interval=5m&limit=2",
        kucoin: "https://api.kucoin.com/api/v1/market/candles?type=5min&symbol=BNB-USDT",
        gate: "https://api.gateio.ws/api/v4/spot/candlesticks?currency_pair=BNB_USDT&interval=5m&limit=2",
        bitget: "https://api.bitget.com/api/v2/spot/market/candles?symbol=BNBUSDT&granularity=5min&limit=2",
      };
      const res = {};
      await Promise.all(Object.entries(urls).map(async ([k, u]) => {
        try { const r = await fetch(u); res[k] = r.status; } catch (e) { res[k] = e.message; }
      }));
      if (url.searchParams.get("mkt")) { const t0 = Date.now(); res.market = await marketContext("SOLUSDT"); res.market_ms = Date.now() - t0; }
      if (url.searchParams.get("ai")) {
        const m = [{ role: "user", content: "Reply with the single word OK." }];
        for (const [n, f] of [["groq", groqRead], ["workers_ai", cfRead]]) {
          try { res[n] = String(await f(env, m)).slice(0, 40); } catch (e) { res[n] = e.message; }
        }
      }
      return Response.json(res);
    }
    return new Response("Signal scanner. Signal only, no orders.", { status: 200 });
  },
};
