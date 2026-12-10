-- Signal scanner storage for the Cloudflare Worker + weekly GitHub Action.
-- Only the service role key can read or write (RLS on, no policies, no grants to anon/authenticated).

create table if not exists public.scanner_signals (
  id bigserial primary key,
  symbol text not null,
  setup text not null,
  regime text,
  candle_time bigint not null,          -- open time (ms) of the 5m signal candle
  entry double precision not null,
  stop double precision not null,
  target double precision not null,
  score int not null default 0,
  reasons text,
  status text not null default 'open',  -- open | win | loss | expired
  closed_time bigint,
  exit_price double precision,
  pnl_pct double precision,              -- after 0.2% round-trip fees
  sent boolean not null default true,    -- false = shadow signal (held back by the improver)
  created_at timestamptz not null default now(),
  unique (symbol, setup, candle_time)
);
create index if not exists scanner_signals_open on public.scanner_signals (status) where status = 'open';
create index if not exists scanner_signals_closed on public.scanner_signals (setup, closed_time);

create table if not exists public.scanner_state (
  id int primary key default 1 check (id = 1),
  params jsonb not null default '{}'::jsonb,     -- tuned setup settings (overrides of defaults)
  blocked jsonb not null default '[]'::jsonb,    -- ["setup:SYMBOL", "setup:*"]
  min_score jsonb not null default '{}'::jsonb,  -- {"range_bounce": 2}
  last_tune bigint not null default 0,
  updated_at timestamptz not null default now()
);
insert into public.scanner_state (id) values (1) on conflict do nothing;

create table if not exists public.scanner_history (
  id bigserial primary key,
  at timestamptz not null default now(),
  change text not null
);

alter table public.scanner_signals enable row level security;
alter table public.scanner_state enable row level security;
alter table public.scanner_history enable row level security;
revoke all on public.scanner_signals, public.scanner_state, public.scanner_history from anon, authenticated;
revoke all on sequence public.scanner_signals_id_seq, public.scanner_history_id_seq from anon, authenticated;

-- Learn from closed signals (same rules as scanner/improver.py learn()):
--  * block setup:SYMBOL or setup:* when the last 50 closed (need 20+) average < 0
--  * unblock when that average turns > 0 (shadow signals keep being scored)
--  * min score = threshold (0..3) with the best positive average over the last 100, 15+ signals
-- Returns the list of changes, also written to scanner_history.
create or replace function public.scanner_learn()
returns setof text
language plpgsql
security definer
set search_path = public
as $$
declare
  st record;
  g record;
  v_blocked jsonb;
  mins jsonb;
  msg text;
  best int; best_avg double precision; t int; n int; a double precision; cur int;
begin
  select * into st from scanner_state where id = 1 for update;
  v_blocked := st.blocked;
  mins := st.min_score;

  for g in
    with ranked as (
      select setup, symbol, pnl_pct,
             row_number() over (partition by setup, symbol order by closed_time desc) as rs,
             row_number() over (partition by setup order by closed_time desc) as ra
      from scanner_signals where status <> 'open' and pnl_pct is not null
    )
    select setup || ':' || symbol as k, count(*) as n, avg(pnl_pct) as a from ranked where rs <= 50 group by setup, symbol
    union all
    select setup || ':*', count(*), avg(pnl_pct) from ranked where ra <= 50 group by setup
  loop
    if g.n >= 20 then
      if g.a < 0 and not v_blocked ? g.k then
        v_blocked := v_blocked || to_jsonb(g.k);
        msg := format('blocked %s: avg %s%% over last %s', g.k, (case when g.a >= 0 then '+' else '' end) || round((g.a * 100)::numeric, 2), g.n);
        insert into scanner_history(change) values (msg); return next msg;
      elsif g.a > 0 and v_blocked ? g.k then
        v_blocked := v_blocked - g.k;
        msg := format('unblocked %s: avg %s%% over last %s', g.k, (case when g.a >= 0 then '+' else '' end) || round((g.a * 100)::numeric, 2), g.n);
        insert into scanner_history(change) values (msg); return next msg;
      end if;
    end if;
  end loop;

  for g in select distinct setup from scanner_signals where status <> 'open' loop
    best := null; best_avg := 0;
    for t in 0..3 loop
      select count(*), avg(pnl_pct) into n, a from (
        select score, pnl_pct from scanner_signals
        where setup = g.setup and status <> 'open' and pnl_pct is not null
        order by closed_time desc limit 100) r
      where r.score >= t;
      if n >= 15 and a > best_avg + 1e-12 then best := t; best_avg := a; end if;
    end loop;
    cur := coalesce((mins ->> g.setup)::int, 0);
    if best is not null and best <> cur then
      mins := jsonb_set(mins, array[g.setup], to_jsonb(best));
      msg := format('%s min score %s -> %s', g.setup, cur, best);
      insert into scanner_history(change) values (msg); return next msg;
    end if;
  end loop;

  update scanner_state s set blocked = v_blocked, min_score = mins, updated_at = now() where s.id = 1;
  return;
end;
$$;
revoke all on function public.scanner_learn() from public, anon, authenticated;
grant execute on function public.scanner_learn() to service_role;
