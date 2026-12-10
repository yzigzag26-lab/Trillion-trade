// AI read is appended when AI answers, skipped cleanly when it fails.
import assert from "node:assert/strict";
import { aiRead } from "../src/index.js";
const ctx = { pair: "BTCUSDT", setup: "range_bounce" };
assert.equal(await aiRead({}, ctx), "");
let seen;
const ok = await aiRead({ AI: { run: async (m, i) => { seen = i; return { response: " Looks fine, watch the stop. " }; } } }, ctx);
assert.equal(ok, "\n\nAI read: Looks fine, watch the stop.");
assert.ok(seen.messages[1].content.includes("BTCUSDT"));
assert.equal(await aiRead({ AI: { run: async () => { throw new Error("quota"); } } }, ctx), "");
console.log("ai OK");
// Groq first, Workers AI backup
const realFetch = globalThis.fetch;
globalThis.fetch = async (u) => { assert.ok(String(u).includes("groq")); return new Response(JSON.stringify({ choices: [{ message: { content: "Groq says fine." } }] })); };
assert.equal(await aiRead({ GROQ_API_KEY: "x", AI: { run: async () => ({ response: "cf" }) } }, ctx), "\n\nAI read: Groq says fine.");
globalThis.fetch = async () => new Response("", { status: 429 });
assert.equal(await aiRead({ GROQ_API_KEY: "x", AI: { run: async () => ({ response: "cf backup" }) } }, ctx), "\n\nAI read: cf backup");
globalThis.fetch = realFetch;
console.log("ai groq OK");
// RSS parsing and headline picking
const { parseRss, headlines } = await import("../src/index.js");
const now = Date.parse("2026-12-10T20:00:00Z");
const xml = `<rss><item><title><![CDATA[Bitcoin ETF sees record outflow]]></title><pubDate>Thu, 10 Dec 2026 19:00:00 +0000</pubDate></item>
<item><title>Solana upgrade ships</title><pubDate>Thu, 10 Dec 2026 18:00:00 +0000</pubDate></item>
<item><title>Old bitcoin story</title><pubDate>Mon, 07 Dec 2026 18:00:00 +0000</pubDate></item></rss>`;
assert.equal(parseRss(xml).length, 3);
globalThis.fetch = async () => new Response(xml);
const h = await headlines("BTCUSDT", now);
assert.deepEqual(h, ["60m ago: Bitcoin ETF sees record outflow"]);
globalThis.fetch = realFetch;
console.log("news OK");
