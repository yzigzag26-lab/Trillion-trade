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
