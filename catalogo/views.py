from django.shortcuts import redirect, render

from administracion.modelos import TABLA, Producto
from administracion.supabase_client import get_supabase


def principal(request):
	return render(request, "catalogo/index.html")


def shop_main(request):
	try:
		filas = (
			get_supabase()
			.table(TABLA)
			.select('*, categorias(nombre)')
			.order('creado_en')
			.execute()
			.data
		)
		productos = Producto.desde_filas(filas)
	except Exception:
		productos = []

	return render(request, "catalogo/shop_main.html", {'productos': productos})


def producto_detalle(request, pid):
	try:
		filas = (
			get_supabase()
			.table(TABLA)
			.select('*, categorias(nombre)')
			.eq('id', pid)
			.limit(1)
			.execute()
			.data
		)
		producto = Producto.desde_fila(filas[0]) if filas else None
	except Exception:
		producto = None

	if not producto:
		return redirect('catalogo:shop_main')

	return render(request, 'catalogo/producto_detalle.html', {'producto': producto})
