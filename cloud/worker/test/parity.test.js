// Checks the JS port gives the same indicators and signals as the Python scanner.
import fs from "node:fs";
import assert from "node:assert/strict";
import { parseKlines, add5m, add15m, check, resolve, formatAlert } from "../src/core.js";

const fx = JSON.parse(fs.readFileSync(new URL("./fixture.json", import.meta.url)));
const toRow = (r) => [r[0], String(r[1]), String(r[2]), String(r[3]), String(r[4]), String(r[5]), r[6]];
const slice = (c, n) => Object.fromEntries(Object.entries(c).map(([k, v]) => [k, v.slice(0, n)]));
const close = (a, b, tol = 1e-6) => (Number.isNaN(a) && b === null) || Math.abs(a - b) <= tol * Math.max(1, Math.abs(b));

let checked = 0;
for (const [sym, f] of Object.entries(fx)) {
  const c5 = parseKlines(f.k5.map(toRow), Infinity), c15 = parseKlines(f.k15.map(toRow), Infinity);
  const a5 = add5m(c5), a15 = add15m(c15);
  for (const k of ["ema20", "rsi", "atr", "bb_lo"]) f.ind[k].forEach((v, j) => assert.ok(close(a5[k].at(-50 + j), v), `${sym} ${k}`));
  for (const k of ["adx", "ema200"]) f.ind[k].forEach((v, j) => assert.ok(close(a15[k].at(-50 + j), v), `${sym} ${k}`));
  const js = [];
  for (let i = 300; i < c5.close.length; i++) {
    const s = check(sym, add5m(slice(c5, i + 1)), a15, {});
    if (s) js.push([i, s.setup, s.entry, s.stop, s.target, s.score]);
  }
  assert.equal(js.length, f.sigs.length, `${sym} signal count`);
  js.forEach((s, j) => {
    const p = f.sigs[j];
    assert.equal(s[0], p[0]); assert.equal(s[1], p[1]); assert.equal(s[5], p[5], `${sym} score`);
    for (const k of [2, 3, 4]) assert.ok(close(s[k], p[k], 1e-7), `${sym} level`);
  });
  checked += js.length;
}
// resolve: stop wins a tie
const sig = { candle_time: 0, entry: 100, stop: 99, target: 101 };
const c = { open_time: [0, 1], close: [100, 100], high: [100, 102], low: [100, 98], close_time: [1, 2] };
assert.equal(resolve(sig, c).status, "loss");
assert.match(formatAlert({ symbol: "BTCUSDT", setup: "range_bounce", regime: "range", candle_time: Date.UTC(2026, 11, 10, 14, 45), entry: 100, stop: 99, target: 102, score: 2, reasons: "x" }, 3), /Enter by <b>16:00 WAT<\/b>[\s\S]*Sell by <b>19:50 WAT<\/b> \(10 Dec\)/);
console.log(`parity OK: ${checked} signals match Python across ${Object.keys(fx).length} pairs`);
