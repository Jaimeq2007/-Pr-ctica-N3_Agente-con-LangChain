-- Lo ejecuta automáticamente setup_supabase.py. No hace falta copiarlo a mano.
create extension if not exists vector with schema extensions;

create table if not exists public.documentos (
  id bigint generated always as identity primary key,
  fuente text not null,
  pagina int,
  fragmento int not null,
  contenido text not null,
  embedding extensions.vector(768) not null
);
create index if not exists documentos_embedding_idx
  on public.documentos using hnsw (embedding extensions.vector_cosine_ops);

alter table public.documentos enable row level security;
revoke all on public.documentos from anon, authenticated;
grant select on public.documentos to authenticated;
grant all on public.documentos to service_role;
drop policy if exists "leer documentos" on public.documentos;
create policy "leer documentos" on public.documentos for select to authenticated using (true);

create or replace function public.match_documentos(
  query_embedding extensions.vector(768),
  match_count int default 4
)
returns table (fuente text, pagina int, fragmento int, contenido text, similitud float)
language sql stable
set search_path = public, extensions
as $$
  select d.fuente, d.pagina, d.fragmento, d.contenido,
         1 - (d.embedding <=> query_embedding) as similitud
  from public.documentos d
  order by d.embedding <=> query_embedding
  limit least(greatest(match_count, 1), 8);
$$;
revoke execute on function public.match_documentos from public, anon;
grant execute on function public.match_documentos to authenticated, service_role;

create table if not exists public.conversaciones (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null default auth.uid() references auth.users (id) on delete cascade,
  titulo text not null check (char_length(titulo) <= 60),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
alter table public.conversaciones enable row level security;
revoke all on public.conversaciones from anon, authenticated;
grant select, insert, update, delete on public.conversaciones to authenticated;
drop policy if exists "solo mis conversaciones" on public.conversaciones;
create policy "solo mis conversaciones" on public.conversaciones
  for all to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

-- Perfil de aprendizaje de cada conversación (idioma y nivel).
alter table public.conversaciones
  add column if not exists idioma text not null default 'Inglés' check (char_length(idioma) <= 30),
  add column if not exists nivel text not null default 'A1' check (char_length(nivel) <= 10);
