-- 0023 · Il riepilogo dei crediti legge il piano dell'utente giusto
--
-- `ai_credits_summary` confrontava `profiles.id` con l'id dell'utente: la riga
-- non veniva mai trovata e ogni account risultava `free`, anche con un piano a
-- pagamento. Il backend legge già il piano dal profilo, quindi il deploy non
-- dipende da questa correzione; la funzione torna comunque coerente.

create or replace function public.ai_credits_summary(p_user_id uuid)
returns table (plan text, used integer)
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
  v_month_start timestamptz := date_trunc('month', (now() at time zone 'utc')) at time zone 'utc';
begin
  return query
    select coalesce(
             (select p.plan from public.profiles p where p.user_id = p_user_id),
             'free'
           ) as plan,
           greatest(0, coalesce(
             (select sum(e.credits) from public.usage_events e
               where e.user_id = p_user_id and e.created_at >= v_month_start), 0
           ))::int as used;
end;
$$;

revoke all on function public.ai_credits_summary(uuid) from public, anon, authenticated;
grant execute on function public.ai_credits_summary(uuid) to service_role;
