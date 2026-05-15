create extension if not exists pgcrypto;
create extension if not exists vector with schema extensions;

create schema if not exists mira_private;

create table if not exists public.style_sessions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references auth.users(id) on delete set null,
  questionnaire jsonb not null,
  image_storage_key text not null,
  image_delete_after timestamptz not null,
  image_deleted_at timestamptz,
  image_signals jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create table if not exists public.style_profiles (
  id uuid primary key default gen_random_uuid(),
  session_id uuid not null references public.style_sessions(id) on delete cascade,
  profile jsonb not null,
  agent_trace jsonb not null default '[]'::jsonb,
  created_at timestamptz not null default now()
);

create table if not exists public.feedback_events (
  id uuid primary key default gen_random_uuid(),
  session_id uuid not null references public.style_sessions(id) on delete cascade,
  rating int not null check (rating between 1 and 5),
  signal text not null check (signal in ('useful', 'too_generic', 'wrong_budget', 'wrong_skin_type', 'unsafe', 'other')),
  comment text,
  created_at timestamptz not null default now()
);

create table if not exists public.style_references (
  id text primary key,
  title text not null,
  body text not null,
  tags text[] not null default '{}',
  citation text not null,
  embedding extensions.vector(1536),
  created_at timestamptz not null default now()
);

create table if not exists public.product_catalog (
  id text primary key,
  name text not null,
  category text not null,
  price_cny int not null check (price_cny >= 0),
  skin_types text[] not null,
  scenarios text[] not null,
  tags text[] not null default '{}',
  created_at timestamptz not null default now()
);

create index if not exists idx_style_sessions_delete_after
  on public.style_sessions (image_delete_after)
  where image_deleted_at is null;

create index if not exists idx_style_profiles_session_id
  on public.style_profiles (session_id);

create index if not exists idx_feedback_events_session_id
  on public.feedback_events (session_id);

create index if not exists idx_style_references_tags
  on public.style_references using gin (tags);

create index if not exists idx_product_catalog_filters
  on public.product_catalog (price_cny);

create index if not exists idx_product_catalog_skin_types
  on public.product_catalog using gin (skin_types);

create index if not exists idx_product_catalog_scenarios
  on public.product_catalog using gin (scenarios);

create index if not exists idx_style_references_embedding
  on public.style_references using hnsw (embedding extensions.vector_cosine_ops);

alter table public.style_sessions enable row level security;
alter table public.style_profiles enable row level security;
alter table public.feedback_events enable row level security;
alter table public.style_references enable row level security;
alter table public.product_catalog enable row level security;

revoke all on table public.style_sessions from anon, authenticated;
revoke all on table public.style_profiles from anon, authenticated;
revoke all on table public.feedback_events from anon, authenticated;
revoke all on table public.style_references from anon, authenticated;
revoke all on table public.product_catalog from anon, authenticated;

grant select, insert, update, delete on table public.style_sessions to service_role;
grant select, insert, update, delete on table public.style_profiles to service_role;
grant select, insert, update, delete on table public.feedback_events to service_role;
grant select, insert, update, delete on table public.style_references to service_role;
grant select, insert, update, delete on table public.product_catalog to service_role;

create policy "service role can manage style sessions"
  on public.style_sessions for all
  to service_role
  using (true)
  with check (true);

create policy "service role can manage style profiles"
  on public.style_profiles for all
  to service_role
  using (true)
  with check (true);

create policy "service role can manage feedback events"
  on public.feedback_events for all
  to service_role
  using (true)
  with check (true);

create policy "service role can manage style references"
  on public.style_references for all
  to service_role
  using (true)
  with check (true);

create policy "service role can manage product catalog"
  on public.product_catalog for all
  to service_role
  using (true)
  with check (true);

create or replace function mira_private.mark_expired_images_deleted()
returns integer
language plpgsql
security invoker
set search_path = public
as $$
declare
  updated_count integer;
begin
  update public.style_sessions
  set image_deleted_at = now()
  where image_deleted_at is null
    and image_delete_after <= now();

  get diagnostics updated_count = row_count;
  return updated_count;
end;
$$;

grant usage on schema mira_private to service_role;
grant execute on function mira_private.mark_expired_images_deleted() to service_role;

