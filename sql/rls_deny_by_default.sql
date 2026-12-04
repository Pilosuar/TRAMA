-- ============================================================
-- RLS deny-by-default en las 4 tablas (rúbrica criterio 5)
--   categorias, productos, clientes, ventas
-- Sin políticas: solo la service key (bypass RLS) accede;
-- la key pública (anon) no ve ni una fila.
-- Idempotente: se puede ejecutar cuantas veces se quiera.
-- Ejecutar en el SQL Editor de Supabase (rol postgres).
-- ============================================================

-- 1) Activar RLS en las 4 tablas
alter table public.categorias enable row level security;
alter table public.productos   enable row level security;
alter table public.clientes    enable row level security;
alter table public.ventas      enable row level security;

-- 2) Garantizar estado deny-by-default: eliminar cualquier política
--    que haya creado alguien (p. ej. una lectura pública accidental)
do $$
declare
	p record;
begin
	for p in
		select policyname, tablename
		from pg_policies
		where schemaname = 'public'
			and tablename in ('categorias', 'productos', 'clientes', 'ventas')
	loop
		execute format('drop policy %I on public.%I', p.policyname, p.tablename);
	end loop;
end $$;

-- 3) Verificación: las 4 deben dar rls_activa = true
--    y la query pública (anon) debe devolver 0 filas
select c.relname as tabla, c.relrowsecurity as rls_activa
from pg_class c
join pg_namespace n on n.oid = c.relnamespace
where n.nspname = 'public'
	and c.relname in ('categorias', 'productos', 'clientes', 'ventas')
order by c.relname;
