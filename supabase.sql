-- Run once in a dedicated Supabase project with email confirmation enabled.
create table if not exists public.search_history (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  created_at timestamptz not null default now(),
  report jsonb not null
);
create index if not exists history_recent on public.search_history(user_id, created_at desc, id desc);
alter table public.search_history enable row level security;
revoke all on public.search_history from public, anon, authenticated;
grant select, delete on public.search_history to authenticated;
grant insert (id,user_id,report) on public.search_history to authenticated;
drop policy if exists medverify_owner on public.search_history;
create policy medverify_owner on public.search_history for all to authenticated
using ((select auth.uid())=user_id) with check ((select auth.uid())=user_id);

create or replace function public.trim_medverify_history() returns trigger
language plpgsql security invoker set search_path='' as $$
begin
  perform pg_advisory_xact_lock(hashtext(new.user_id::text));
  delete from public.search_history where user_id=new.user_id and id in
    (select id from public.search_history where user_id=new.user_id
     order by created_at desc,id desc offset 20);
  return new;
end;
$$;
drop trigger if exists trim_medverify on public.search_history;
create trigger trim_medverify after insert on public.search_history
for each row execute function public.trim_medverify_history();
