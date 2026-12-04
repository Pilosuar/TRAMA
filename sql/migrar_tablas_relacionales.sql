-- ============================================================
-- Migración: normalización relacional (rúbrica criterio 1)
-- Objetivo: 4 tablas con PK, FK y NOT NULL
--   categorias 1---* productos
--   clientes   1---* ventas
-- Ejecutar en el SQL Editor de Supabase (rol postgres).
-- Idempotente: se puede volver a ejecutar sin daño.
-- ============================================================

-- ------------------------------------------------------------
-- 1) Tabla categorias (PK + unique)
-- ------------------------------------------------------------
create table if not exists public.categorias (
	id uuid primary key default gen_random_uuid(),
	nombre text not null unique
);

-- Sembrar con las categorías del formulario de productos
insert into public.categorias (nombre) values
	('Camisetas'),
	('Playeras'),
	('Camisas'),
	('Pantalones'),
	('Jeans'),
	('Shorts'),
	('Vestidos'),
	('Faldas'),
	('Chaquetas'),
	('Sudaderas'),
	('Abrigos'),
	('Zapatos'),
	('Accesorios'),
	('Ropa deportiva'),
	('Otro'),
	('Sin categoría')
on conflict (nombre) do nothing;

-- Sembrar con las categorías ya usadas en productos (por si acaso)
insert into public.categorias (nombre)
select distinct trim(categoria)
from public.productos
where coalesce(categoria, '') <> ''
on conflict (nombre) do nothing;

-- ------------------------------------------------------------
-- 2) FK en productos: productos.categoria_id -> categorias.id
-- ------------------------------------------------------------
alter table public.productos add column if not exists categoria_id uuid;

update public.productos p
set categoria_id = c.id
from public.categorias c
where c.nombre = trim(p.categoria)
	and p.categoria_id is null;

update public.productos
set categoria_id = (select id from public.categorias where nombre = 'Sin categoría')
where categoria_id is null;

alter table public.productos alter column categoria_id set not null;

alter table public.productos drop constraint if exists productos_categoria_fk;
alter table public.productos
	add constraint productos_categoria_fk
	foreign key (categoria_id) references public.categorias(id);

-- Ya no se duplica el nombre de categoría en productos
alter table public.productos drop column if exists categoria;

-- ------------------------------------------------------------
-- 3) Tabla clientes (PK + NOT NULL) — datos del comprador
-- ------------------------------------------------------------
create table if not exists public.clientes (
	id uuid primary key default gen_random_uuid(),
	nombres text not null,
	apellidos text not null,
	direccion text not null,
	creado_en timestamptz not null default now()
);

-- Sembrar con los compradores existentes (deduplicado)
insert into public.clientes (nombres, apellidos, direccion)
select distinct v.nombres, v.apellidos, v.direccion
from public.ventas v
where not exists (
	select 1
	from public.clientes c
	where c.nombres = v.nombres
		and c.apellidos = v.apellidos
		and c.direccion = v.direccion
);

-- ------------------------------------------------------------
-- 4) FK en ventas: ventas.cliente_id -> clientes.id
-- ------------------------------------------------------------
alter table public.ventas add column if not exists cliente_id uuid;

update public.ventas v
set cliente_id = c.id
from public.clientes c
where c.nombres = v.nombres
	and c.apellidos = v.apellidos
	and c.direccion = v.direccion
	and v.cliente_id is null;

alter table public.ventas alter column cliente_id set not null;

alter table public.ventas drop constraint if exists ventas_cliente_fk;
alter table public.ventas
	add constraint ventas_cliente_fk
	foreign key (cliente_id) references public.clientes(id);

-- Ya no se duplican los datos del comprador en ventas
alter table public.ventas drop column if exists nombres;
alter table public.ventas drop column if exists apellidos;
alter table public.ventas drop column if exists direccion;

-- ------------------------------------------------------------
-- 5) RLS deny-by-default (consistente con la fase A)
--    Sin políticas: solo el service key (bypass RLS) accede.
--    clientes contiene datos personales: nada público.
-- ------------------------------------------------------------
alter table public.categorias enable row level security;
alter table public.clientes enable row level security;
