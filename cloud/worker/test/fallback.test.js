// Binance down -> OKX used and converted; both down -> DATA DOWN alert.
import assert from "node:assert/strict";
import { scan, okxKlines } from "../src/index.js";

const T0 = Date.UTC(2026, 11, 10, 20, 0); // minute 0 of the hour
const okxRows = (bar, n, after) => {
  const step = bar === "5m" ? 300_000 : 900_000, top = after ? +after - step : T0 - step;
  return Array.from({ length: n }, (_, i) => [String(top - i * step), "100", "101", "99", "100.5", "12", "0", "0", "1"]);
};
let binanceUp = false, okxUp = true; const tg = [], okxCalls = [];
globalThis.fetch = async (url, init = {}) => {
  url = String(url); const json = (b) => new Response(JSON.stringify(b), { status: 200 });
  if (url.includes("binance")) return binanceUp ? json([]) : new Response("", { status: 451 });
  if (url.includes("okx")) {
    okxCalls.push(url); if (!okxUp) return new Response("", { status: 503 });
    const q = new URL(url).searchParams;
    return json({ code: "0", msg: "", data: okxRows(q.get("bar"), +q.get("limit"), q.get("after")) });
  }
  if (url.includes("scanner_state")) return json([{ params: {}, blocked: [], min_score: {} }]);
  if (url.includes("status=eq.open")) return json([]);
  if (url.includes("scanner_signals")) return json([JSON.parse(init.body)]);
  if (url.includes("telegram")) { tg.push(JSON.parse(init.body).text); return json({ ok: true }); }
  throw new Error("unexpected " + url);
};

const k = await okxKlines("BTCUSDT", "15m", 600);
assert.equal(k.length, 600);
assert.ok(okxCalls.some((u) => u.includes("instId=BTC-USDT") && u.includes("after=")));
assert.ok(k[0][0] < k[599][0]);                         // oldest first, like Binance
assert.equal(k[1][0] - k[0][0], 900_000);
assert.equal(k[0][6], k[0][0] + 900_000 - 1);           // close time
assert.equal(typeof k[0][4], "string");

const env = { SUPABASE_URL: "https://x.supabase.co", SUPABASE_SERVICE_KEY: "k", TELEGRAM_BOT_TOKEN: "t", TELEGRAM_CHAT_ID: "1" };
const realNow = Date.now; Date.now = () => T0 + 1000;
let r = await scan(env, ["BTCUSDT"]);
assert.equal(r.pairs, 1); assert.equal(r.src.okx, 2); assert.ok(!r.src.binance);
assert.ok(!tg.some((m) => m.startsWith("DATA DOWN")));

okxUp = false;
r = await scan(env, ["ETHUSDT"]);
assert.equal(r.pairs, 0);
assert.ok(tg.some((m) => m.startsWith("DATA DOWN") && m.includes("ETHUSDT")));
tg.length = 0; Date.now = () => T0 + 10 * 60_000;     // minute 10: no repeat alert
await scan(env, ["ETHUSDT"]);
assert.equal(tg.length, 0);
Date.now = realNow;
console.log("fallback OK");
