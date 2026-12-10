# Free hosting: Cloudflare Worker + Supabase + GitHub Actions

Signal only. Nothing here connects to an exchange account or places orders.

| Part | Where | Cost |
|---|---|---|
| Scan + alerts + exit alerts | Cloudflare Worker, cron every minute (one pair per minute) | Free plan |
| Journal + what the bot learned | Supabase `trillion-trade-data` (tables `scanner_*`, function `scanner_learn`) | Free plan |
| Learning after each closed signal | `scanner_learn()` inside Supabase | Free |
| Weekly walk-forward tune | GitHub Actions `scanner weekly tune` (Mon 00:00 WAT) | Free |

Supabase tables are already created (migration `cloud/supabase/001_scanner.sql`, RLS on, no public access).

## Deploy the Worker (about 5 minutes)

```bash
cd cloud/worker
npm install
npx wrangler login                     # opens Cloudflare in your browser
npx wrangler secret put SUPABASE_URL           # https://wrcgoakpzvgaccajrumk.supabase.co
npx wrangler secret put SUPABASE_SERVICE_KEY   # Supabase > Project Settings > API keys > service_role / secret
npx wrangler secret put TELEGRAM_BOT_TOKEN     # from @BotFather
npx wrangler secret put TELEGRAM_CHAT_ID       # from @userinfobot
npx wrangler deploy
```

Then open `https://signal-scanner.<your-subdomain>.workers.dev/health`.
`"ok": true` means Cloudflare can read prices. `"using"` says which feed answered: Binance's public feed first, then MEXC, then OKX. From Cloudflare, Binance (403/451) and OKX (429) were blocked on 2026-12-10, so MEXC does the work. Each alert also carries a short "AI read": Groq first (Worker secret GROQ_API_KEY), Cloudflare Workers AI as backup; if AI fails, the alert still goes out. If both fail, the bot sends a "DATA DOWN" Telegram message at most once an hour.

Change `BALANCE` in `wrangler.toml` to what you trade with (default 3 USDT) and run `npx wrangler deploy` again.

## Weekly tune

GitHub repo > Settings > Secrets and variables > Actions > add `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`,
`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`. Run it once by hand from the Actions tab.

## Tests

`cd cloud/worker && npm test` checks the JS port gives the same signals as the Python scanner.

## Free-plan limits

10 ms CPU per run: each run scans one pair (cold run about 5 ms). Each pair is checked once per
5m candle, at most 4 minutes after it closes. About 1,440 runs a day, well under the 100,000 limit.
