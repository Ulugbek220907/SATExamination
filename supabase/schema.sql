-- Tables for the practice site, in its own Supabase project (never in TestDay's). Safe to run again.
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
  visitor uuid,                              -- whose it is: users.id, or a browser's random number from before sign-in
  module smallint not null default 0,        -- the module that is open now
  answers jsonb not null default '{}'::jsonb,
  module_started timestamptz,                -- empty until the student presses Begin
  created timestamptz not null default now(),
  finished timestamptz,
  correct smallint,                          -- filled in when the test is finished
  total smallint
);
create index if not exists attempts_visitor on public.attempts (visitor, created desc);
create index if not exists attempts_test_created on public.attempts (test_id, created desc);

create table if not exists public.users (
  id uuid primary key default gen_random_uuid(),
  google_sub text not null unique,           -- Google's own number for the account; it never changes
  email text not null,
  name text not null,
  created timestamptz not null default now(),
  last_seen timestamptz not null default now()
);

alter table public.users enable row level security;
alter table public.tests enable row level security;
alter table public.attempts enable row level security;
revoke all on public.users, public.tests, public.attempts from anon, authenticated;
-- New Supabase projects no longer open new tables to the API by themselves.
grant select, insert, update on public.users, public.tests, public.attempts to service_role;
