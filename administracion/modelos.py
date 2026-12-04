from dataclasses import dataclass
from decimal import Decimal

import cloudinary
import cloudinary.utils

TABLA = 'productos'


def nombre_categoria(fila):
	"""Extrae el nombre de categoría de una fila con el JOIN categorias(nombre)."""
	cat = fila.get('categorias')
	if isinstance(cat, dict):
		return cat.get('nombre') or ''
	if isinstance(cat, list) and cat:
		return cat[0].get('nombre') or ''
	cat = fila.get('categoria')
	return cat or ''


def con_comprador(venta):
	"""Aplana el JOIN clientes(*) a venta.nombres/apellidos/direccion."""
	cliente = venta.get('clientes') or {}
	if isinstance(cliente, list):
		cliente = cliente[0] if cliente else {}
	if isinstance(cliente, dict):
		venta['nombres'] = cliente.get('nombres') or ''
		venta['apellidos'] = cliente.get('apellidos') or ''
		venta['direccion'] = cliente.get('direccion') or ''
	return venta


@dataclass
class Producto:
	id: str = ''
	nombre: str = ''
	precio: Decimal = Decimal('0')
	talla: str = 'Única'
	stock: int = 0
	descripcion: str = ''
	imagen: str = ''
	categoria: str = ''
	creado_en: str = ''

	@classmethod
	def desde_fila(cls, fila):
		"""Convierte una fila devuelta por Supabase en un Producto."""
		return cls(
			id=fila.get('id', ''),
			nombre=fila.get('nombre', ''),
			precio=Decimal(str(fila.get('precio', 0) or 0)),
			talla=fila.get('talla') or 'Única',
			stock=int(fila.get('stock', 0) or 0),
			descripcion=fila.get('descripcion') or '',
			imagen=fila.get('imagen') or '',
			categoria=nombre_categoria(fila),
			creado_en=fila.get('creado_en') or '',
		)

	@classmethod
	def desde_filas(cls, filas):
		"""Convierte una lista de filas en una lista de Productos."""
		return [cls.desde_fila(f) for f in filas]

	@property
	def url_imagen(self):
		"""URL de entrega en Cloudinary con optimización q_auto,f_auto."""
		if not self.imagen:
			return ''
		return cloudinary.utils.cloudinary_url(
			self.imagen,
			secure=True,
			quality='auto',
			fetch_format='auto',
		)[0]

	def a_fila(self):
		"""Dict listo para insert/update (sin id ni creado_en: los genera la BD).

		La categoría se guarda como categoria_id (FK) desde la vista.
		"""
		return {
			'nombre': self.nombre,
			'precio': float(self.precio),
			'talla': self.talla,
			'stock': self.stock,
			'descripcion': self.descripcion,
			'imagen': self.imagen,
		}
