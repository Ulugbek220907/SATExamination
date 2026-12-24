-- Tables for the SAT practice site. Run once in the new, empty Supabase project (never in TestDay's).
-- Row level security is on and there are no policies: only the server, with its secret key, can read or write.

create table if not exists public.tests (
  id text primary key check (id ~ '^[a-z0-9][a-z0-9-]{0,60}$'),
  published boolean not null default false,
  body jsonb not null,               -- the whole test file, answers included
  updated_at timestamptz not null default now()
);

create table if not exists public.attempts (
  id uuid primary key default gen_random_uuid(),
  test_id text not null references public.tests (id),
  module smallint not null default 0,        -- the module that is open now
  answers jsonb not null default '{}'::jsonb,
  module_started timestamptz,                -- empty until the student presses Begin
  created timestamptz not null default now(),
  finished timestamptz
);
create index if not exists attempts_test_created on public.attempts (test_id, created desc);

alter table public.tests enable row level security;
alter table public.attempts enable row level security;
revoke all on public.tests, public.attempts from anon, authenticated;
