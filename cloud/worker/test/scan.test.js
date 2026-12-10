// End-to-end scan with Binance, Supabase and Telegram mocked.
import fs from "node:fs";
import assert from "node:assert/strict";
import { scan } from "../src/index.js";

const f = JSON.parse(fs.readFileSync(new URL("./fixture.json", import.meta.url))).BTCUSDT;
const toRow = (r) => [r[0], String(r[1]), String(r[2]), String(r[3]), String(r[4]), String(r[5]), r[6]];
const cut = f.sigs[0][0];                     // index of a known Python signal
const k5 = f.k5.slice(0, cut + 1).map(toRow).slice(-300);
const k15 = f.k15.map(toRow).filter((r) => r[6] < k5.at(-1)[6] + 1).slice(-600);
const inserted = [], tg = [], patched = [];
const open = [{ id: 7, symbol: "BTCUSDT", setup: "range_bounce", candle_time: k5[0][0], entry: 1e9, stop: 1, target: 2e9, sent: true }];

globalThis.fetch = async (url, init = {}) => {
  url = String(url);
  const json = (b) => new Response(JSON.stringify(b), { status: 200 });
  if (url.includes("binance")) return json(url.includes("15m") ? k15 : k5);
  if (url.includes("scanner_state")) return json([{ params: {}, blocked: [], min_score: {} }]);
  if (url.includes("status=eq.open")) return json(open);
  if (url.includes("id=eq.7")) { patched.push(JSON.parse(init.body)); return new Response(null, { status: 204 }); }
  if (url.includes("rpc/scanner_learn")) return json([{ scanner_learn: "range_bounce min score 0 -> 2" }]);
  if (url.includes("scanner_signals")) { const b = JSON.parse(init.body); inserted.push(b); return json([b]); }
  if (url.includes("telegram")) { tg.push(JSON.parse(init.body).text); return json({ ok: true }); }
  throw new Error("unexpected " + url);
};

const env = { SUPABASE_URL: "https://x.supabase.co", SUPABASE_SERVICE_KEY: "k", TELEGRAM_BOT_TOKEN: "t", TELEGRAM_CHAT_ID: "1", BALANCE: "3" };
const r = await scan(env, ["BTCUSDT"]);
assert.equal(patched[0].status, "expired");            // old signal older than 4h
assert.equal(inserted.length, 1);
assert.equal(inserted[0].setup, f.sigs[0][1]);
assert.ok(tg.some((m) => m.includes("STOP HIT") || m.includes("TARGET HIT") || m.includes("TIME UP")));
assert.ok(tg.some((m) => m.startsWith("Bot learned:")));
assert.equal(tg.some((m) => m.startsWith("🔔")), inserted[0].sent);
console.log("scan OK:", r, "| messages:", tg.map((m) => m.split("\n")[0]));
