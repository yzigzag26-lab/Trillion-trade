import assert from "node:assert/strict";
import { marketContext } from "../src/index.js";
const j = (x) => new Response(JSON.stringify(x));
globalThis.fetch = async (u) => {
  u = String(u);
  if (u.includes("coingecko")) return new Response("", { status: 429 });
  if (u.includes("klines")) return j(Array.from({ length: 8 }, (_, i) => [0, 0, 0, 0, String(100 + i)]));
  const sym = u.match(/symbol=(\w+)/)[1];
  return j({ symbol: sym, priceChangePercent: sym === "BTCUSDT" ? "0.02" : "-0.03" });
};
const m = await marketContext("SOLUSDT", 1e13);
assert.equal(m.top_coins_red_24h, "9 of 10");
assert.equal(m.btc_change_24h_pct, 2);
assert.equal(m.coin_change_7d_pct, 7);
assert.equal(m.btc_dominance_pct, undefined);
globalThis.fetch = async () => { throw new Error("down"); };
assert.deepEqual(Object.keys(await marketContext("SOLUSDT", 2e13)).includes("coin_change_7d_pct"), false);
console.log("market OK", m);
