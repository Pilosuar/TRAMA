-- ============================================================
-- RLS + políticas visibles en las 4 tablas (rúbrica criterio 5)
--   categorias, productos, clientes, ventas
--
-- Estado resultante (deny-by-default, ahora VISIBLE en
-- Supabase > Authentication > Policies):
--   * RLS activo en las 4 tablas
--   * 1 política por tabla: "sin_acceso_publico" deniega todo
--     a los roles públicos (anon, authenticated)
--   * La service key (BYPASSRLS) no queda afectada: el servidor
--     Django sigue leyendo y escribiendo con normalidad
--   * El navegador nunca habla con Supabase, por eso el público
--     no necesita ningún permiso
--
-- Idempotente: se puede ejecutar cuantas veces se quiera.
-- Ejecutar en el SQL Editor de Supabase (rol postgres).
-- ============================================================

-- 1) Activar RLS en las 4 tablas
alter table public.categorias enable row level security;
alter table public.productos   enable row level security;
alter table public.clientes    enable row level security;
alter table public.ventas      enable row level security;

-- 2) Política explícita por tabla: denegar TODO al público.
--    Sin política, RLS ya deniega; con ella, la denegación queda
--    documentada y visible en el dashboard de Supabase.
drop policy if exists "sin_acceso_publico" on public.categorias;
create policy "sin_acceso_publico" on public.categorias
	for all to anon, authenticated
	using (false) with check (false);

drop policy if exists "sin_acceso_publico" on public.productos;
create policy "sin_acceso_publico" on public.productos
	for all to anon, authenticated
	using (false) with check (false);

drop policy if exists "sin_acceso_publico" on public.clientes;
create policy "sin_acceso_publico" on public.clientes
	for all to anon, authenticated
	using (false) with check (false);

drop policy if exists "sin_acceso_publico" on public.ventas;
create policy "sin_acceso_publico" on public.ventas
	for all to anon, authenticated
	using (false) with check (false);

-- 3) Verificación: las 4 deben dar rls_activa = true y politicas = 1
select c.relname as tabla,
	c.relrowsecurity as rls_activa,
	coalesce(p.n_politicas, 0) as politicas
from pg_class c
join pg_namespace n on n.oid = c.relnamespace
left join (
	select tablename, count(*) as n_politicas
	from pg_policies
	where schemaname = 'public'
	group by tablename
) p on p.tablename = c.relname
where n.nspname = 'public'
	and c.relname in ('categorias', 'productos', 'clientes', 'ventas')
order by c.relname;
