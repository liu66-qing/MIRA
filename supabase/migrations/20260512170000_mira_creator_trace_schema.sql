create extension if not exists pgcrypto;
create extension if not exists vector with schema extensions;

-- Creator-level retrieval tables. One creator profile is the retrieval unit,
-- not a single face crop or thumbnail.
create table if not exists public.creator_profiles (
  id uuid primary key default gen_random_uuid(),
  platform text not null check (platform in ('youtube', 'douyin', 'xiaohongshu')),
  platform_creator_id text not null,
  handle text not null,
  display_name text not null,
  avatar_url text,
  bio text,
  style_tags text[] not null default '{}',
  content_tags text[] not null default '{}',
  profile_summary text,
  frame_count int not null default 0 check (frame_count >= 0),
  video_count int not null default 0 check (video_count >= 0),
  quality_score numeric not null default 0 check (quality_score >= 0 and quality_score <= 1),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (platform, platform_creator_id)
);

create table if not exists public.creator_videos (
  id uuid primary key default gen_random_uuid(),
  creator_id uuid not null references public.creator_profiles(id) on delete cascade,
  platform_video_id text not null,
  source_url text,
  title text,
  description text,
  thumbnail_url text,
  published_at timestamptz,
  duration_seconds int check (duration_seconds is null or duration_seconds >= 0),
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  unique (creator_id, platform_video_id)
);

create table if not exists public.creator_frames (
  id uuid primary key default gen_random_uuid(),
  creator_id uuid not null references public.creator_profiles(id) on delete cascade,
  video_id uuid not null references public.creator_videos(id) on delete cascade,
  frame_type text not null check (frame_type in ('thumbnail', 'keyframe', 'face_crop')),
  timestamp_ms int check (timestamp_ms is null or timestamp_ms >= 0),
  storage_key text not null,
  face_detected boolean not null default false,
  face_quality_score numeric check (face_quality_score is null or (face_quality_score >= 0 and face_quality_score <= 1)),
  style_quality_score numeric check (style_quality_score is null or (style_quality_score >= 0 and style_quality_score <= 1)),
  rejection_reason text,
  created_at timestamptz not null default now()
);

create table if not exists public.creator_embeddings (
  id uuid primary key default gen_random_uuid(),
  creator_id uuid not null references public.creator_profiles(id) on delete cascade,
  face_embedding extensions.vector(512),
  style_embedding extensions.vector(512),
  profile_embedding extensions.vector(1536),
  embedding_version text not null default 'arcface_v1+openclip_v1',
  aggregation_method text not null default 'weighted_mean',
  source_frame_ids uuid[] not null default '{}',
  created_at timestamptz not null default now(),
  unique (creator_id, embedding_version)
);

create table if not exists public.match_results (
  id uuid primary key default gen_random_uuid(),
  task_id text not null,
  user_id uuid references auth.users(id) on delete set null,
  creator_id uuid not null references public.creator_profiles(id) on delete cascade,
  rank int not null check (rank > 0),
  final_score numeric not null check (final_score >= 0 and final_score <= 1),
  face_similarity numeric not null default 0 check (face_similarity >= 0 and face_similarity <= 1),
  style_similarity numeric not null default 0 check (style_similarity >= 0 and style_similarity <= 1),
  content_tag_similarity numeric not null default 0 check (content_tag_similarity >= 0 and content_tag_similarity <= 1),
  feedback_score numeric not null default 0 check (feedback_score >= 0 and feedback_score <= 1),
  reason_summary text,
  created_at timestamptz not null default now()
);

create table if not exists public.agent_traces (
  id uuid primary key default gen_random_uuid(),
  task_id text not null unique,
  user_id uuid references auth.users(id) on delete set null,
  status text not null check (status in ('queued', 'running', 'completed', 'partial', 'failed', 'expired')),
  orchestrator_plan jsonb not null default '{}'::jsonb,
  steps jsonb not null default '[]'::jsonb,
  critic_corrections jsonb not null default '[]'::jsonb,
  memory_updates jsonb not null default '[]'::jsonb,
  started_at timestamptz,
  completed_at timestamptz,
  created_at timestamptz not null default now()
);

create table if not exists public.user_feedback (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references auth.users(id) on delete set null,
  task_id text not null,
  profile_id text,
  target_type text not null check (target_type in ('creator', 'style', 'beauty_playbook', 'product', 'outfit', 'overall')),
  target_id text,
  event_type text not null check (
    event_type in ('like', 'dislike', 'save', 'too_expensive', 'wrong_skin_type', 'too_sweet', 'more_daily', 'not_me', 'other')
  ),
  reason text check (reason is null or char_length(reason) <= 500),
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  check (target_type = 'overall' or target_id is not null)
);

create table if not exists public.user_style_memory (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  memory_type text not null,
  target text not null,
  weight numeric not null default 0 check (weight >= -1 and weight <= 1),
  source_feedback_id uuid references public.user_feedback(id) on delete set null,
  last_seen_at timestamptz not null default now(),
  created_at timestamptz not null default now(),
  unique (user_id, memory_type, target)
);

alter table public.product_catalog add column if not exists brand text;
alter table public.product_catalog add column if not exists style_tags text[] not null default '{}';
alter table public.product_catalog add column if not exists scenario_tags text[] not null default '{}';
alter table public.product_catalog add column if not exists suitable_skin_types text[] not null default '{}';
alter table public.product_catalog add column if not exists avoid_skin_types text[] not null default '{}';
alter table public.product_catalog add column if not exists risk_notes text[] not null default '{}';
alter table public.product_catalog add column if not exists source_url text;
alter table public.product_catalog add column if not exists embedding extensions.vector(1536);

create index if not exists idx_creator_profiles_platform_quality
  on public.creator_profiles (platform, quality_score desc);

create index if not exists idx_creator_profiles_style_tags
  on public.creator_profiles using gin (style_tags);

create index if not exists idx_creator_profiles_content_tags
  on public.creator_profiles using gin (content_tags);

create index if not exists idx_creator_videos_creator_id
  on public.creator_videos (creator_id);

create index if not exists idx_creator_frames_creator_id
  on public.creator_frames (creator_id);

create index if not exists idx_creator_frames_video_id
  on public.creator_frames (video_id);

create index if not exists idx_creator_embeddings_face_hnsw
  on public.creator_embeddings using hnsw (face_embedding extensions.vector_cosine_ops)
  where face_embedding is not null;

create index if not exists idx_creator_embeddings_style_hnsw
  on public.creator_embeddings using hnsw (style_embedding extensions.vector_cosine_ops)
  where style_embedding is not null;

create index if not exists idx_creator_embeddings_profile_hnsw
  on public.creator_embeddings using hnsw (profile_embedding extensions.vector_cosine_ops)
  where profile_embedding is not null;

create index if not exists idx_match_results_task_rank
  on public.match_results (task_id, rank);

create index if not exists idx_match_results_creator_id
  on public.match_results (creator_id);

create index if not exists idx_agent_traces_status
  on public.agent_traces (status);

create index if not exists idx_user_feedback_user_created
  on public.user_feedback (user_id, created_at desc);

create index if not exists idx_user_feedback_target
  on public.user_feedback (target_type, target_id);

create index if not exists idx_user_style_memory_user_type
  on public.user_style_memory (user_id, memory_type);

create index if not exists idx_product_catalog_style_tags
  on public.product_catalog using gin (style_tags);

create index if not exists idx_product_catalog_scenario_tags
  on public.product_catalog using gin (scenario_tags);

create index if not exists idx_product_catalog_avoid_skin_types
  on public.product_catalog using gin (avoid_skin_types);

alter table public.creator_profiles enable row level security;
alter table public.creator_videos enable row level security;
alter table public.creator_frames enable row level security;
alter table public.creator_embeddings enable row level security;
alter table public.match_results enable row level security;
alter table public.agent_traces enable row level security;
alter table public.user_feedback enable row level security;
alter table public.user_style_memory enable row level security;

revoke all on table public.creator_profiles from anon, authenticated;
revoke all on table public.creator_videos from anon, authenticated;
revoke all on table public.creator_frames from anon, authenticated;
revoke all on table public.creator_embeddings from anon, authenticated;
revoke all on table public.match_results from anon, authenticated;
revoke all on table public.agent_traces from anon, authenticated;
revoke all on table public.user_feedback from anon, authenticated;
revoke all on table public.user_style_memory from anon, authenticated;

grant select, insert, update, delete on table public.creator_profiles to service_role;
grant select, insert, update, delete on table public.creator_videos to service_role;
grant select, insert, update, delete on table public.creator_frames to service_role;
grant select, insert, update, delete on table public.creator_embeddings to service_role;
grant select, insert, update, delete on table public.match_results to service_role;
grant select, insert, update, delete on table public.agent_traces to service_role;
grant select, insert, update, delete on table public.user_feedback to service_role;
grant select, insert, update, delete on table public.user_style_memory to service_role;

create policy "service role can manage creator profiles"
  on public.creator_profiles for all to service_role using (true) with check (true);
create policy "service role can manage creator videos"
  on public.creator_videos for all to service_role using (true) with check (true);
create policy "service role can manage creator frames"
  on public.creator_frames for all to service_role using (true) with check (true);
create policy "service role can manage creator embeddings"
  on public.creator_embeddings for all to service_role using (true) with check (true);
create policy "service role can manage match results"
  on public.match_results for all to service_role using (true) with check (true);
create policy "service role can manage agent traces"
  on public.agent_traces for all to service_role using (true) with check (true);
create policy "service role can manage user feedback"
  on public.user_feedback for all to service_role using (true) with check (true);
create policy "service role can manage user style memory"
  on public.user_style_memory for all to service_role using (true) with check (true);
