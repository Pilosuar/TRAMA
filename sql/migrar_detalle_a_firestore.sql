-- Fase 3: el detalle de venta pasa a Firestore (colección detalles).
-- La tabla ventas conserva el id del documento en la nueva columna detalle.

alter table public.ventas add column if not exists detalle text;

drop table if exists public.detalle_venta;
