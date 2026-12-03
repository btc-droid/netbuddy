-- Jalankan di Supabase: Dashboard > SQL Editor > New query > paste > Run
create table if not exists public.diagnoses (
  id          uuid primary key default gen_random_uuid(),
  created_at  timestamptz not null default now(),
  session_id  text not null,
  question    text not null,
  answer      text not null,
  tools       jsonb not null default '[]'::jsonb
);

create index if not exists diagnoses_created_at_idx
  on public.diagnoses (created_at desc);

-- Kunci akses: data hanya boleh diakses lewat secret key dari server NetBuddy.
alter table public.diagnoses enable row level security;
revoke all on public.diagnoses from anon, authenticated;
-- (sengaja TANPA policy: publishable/anon key tidak bisa membaca atau menulis tabel ini)
