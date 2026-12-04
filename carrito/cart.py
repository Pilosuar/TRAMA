from decimal import Decimal

from administracion.modelos import TABLA, Producto
from administracion.supabase_client import get_supabase

CLAVE = 'carrito'


def _leer(request):
	carrito = request.session.get(CLAVE, {})
	if not isinstance(carrito, dict):
		return {}
	return carrito


def _guardar(request, carrito):
	request.session[CLAVE] = carrito
	request.session.modified = True


def contador(request):
	"""Total de unidades en el carrito (solo sesión, sin consultar la BD)."""
	total = 0
	for cantidad in _leer(request).values():
		try:
			total += int(cantidad)
		except (TypeError, ValueError):
			continue
	return total


def _cargar_productos(ids):
	"""Devuelve {id: Producto}; ignora ids que ya no existan en Supabase."""
	ids = list(dict.fromkeys(ids))
	if not ids:
		return {}
	try:
		filas = (
			get_supabase()
			.table(TABLA)
			.select('*, categorias(nombre)')
			.in_('id', ids)
			.execute()
			.data
		)
	except Exception:
		return {}
	return {f['id']: Producto.desde_fila(f) for f in filas}


def items(request):
	"""Líneas del carrito con producto y cantidad acotada al stock actual."""
	carrito = _leer(request)
	productos = _cargar_productos(carrito.keys())
	lineas = []
	for pid, cantidad in carrito.items():
		producto = productos.get(pid)
		if not producto or producto.stock <= 0:
			continue
		try:
			cant = int(cantidad)
		except (TypeError, ValueError):
			continue
		if cant <= 0:
			continue
		cant = min(cant, producto.stock)
		lineas.append({
			'producto': producto,
			'cantidad': cant,
			'subtotal': producto.precio * cant,
		})
	return lineas


def total(request):
	return sum((l['subtotal'] for l in items(request)), Decimal('0'))


def agregar(request, pid, cantidad):
	"""Agrega unidades de un producto. Devuelve (nivel, mensaje)."""
	productos = _cargar_productos([pid])
	producto = productos.get(pid)
	if not producto:
		return 'error', 'El producto ya no está disponible.'
	if producto.stock <= 0:
		return 'error', f'"{producto.nombre}" no tiene stock disponible.'
	try:
		cant = int(cantidad)
	except (TypeError, ValueError):
		cant = 1
	cant = max(1, cant)
	carrito = _leer(request)
	nuevo = int(carrito.get(pid, 0)) + cant
	if nuevo > producto.stock:
		nuevo = producto.stock
		carrito[pid] = nuevo
		_guardar(request, carrito)
		return 'warning', (
			f'Solo hay {producto.stock} unidades de "{producto.nombre}"; '
			f'se dejó la cantidad máxima en el carrito.'
		)
	carrito[pid] = nuevo
	_guardar(request, carrito)
	return 'success', f'"{producto.nombre}" agregado al carrito ({nuevo} unidades).'


def actualizar(request, pid, cantidad):
	"""Cambia la cantidad de una línea (0 o negativo = eliminar)."""
	carrito = _leer(request)
	if pid not in carrito:
		return 'error', 'Ese producto no está en el carrito.'
	productos = _cargar_productos([pid])
	producto = productos.get(pid)
	if not producto:
		del carrito[pid]
		_guardar(request, carrito)
		return 'error', 'El producto ya no está disponible y se quitó del carrito.'
	try:
		cant = int(cantidad)
	except (TypeError, ValueError):
		cant = 0
	if cant <= 0:
		del carrito[pid]
		_guardar(request, carrito)
		return 'success', f'"{producto.nombre}" eliminado del carrito.'
	if cant > producto.stock:
		cant = producto.stock
		carrito[pid] = cant
		_guardar(request, carrito)
		return 'warning', (
			f'Solo hay {producto.stock} unidades de "{producto.nombre}"; '
			f'cantidad ajustada.'
		)
	carrito[pid] = cant
	_guardar(request, carrito)
	return 'success', f'Cantidad de "{producto.nombre}" actualizada a {cant}.'


def eliminar(request, pid):
	"""Quita una línea del carrito."""
	carrito = _leer(request)
	if pid not in carrito:
		return 'error', 'Ese producto no está en el carrito.'
	del carrito[pid]
	_guardar(request, carrito)
	return 'success', 'Producto eliminado del carrito.'


def vaciar(request):
	"""Vacía el carrito completo."""
	_guardar(request, {})
	return 'success', 'Carrito vaciado.'
