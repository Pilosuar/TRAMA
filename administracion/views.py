import time
from datetime import datetime, timezone
from decimal import Decimal

import cloudinary
import cloudinary.uploader
from django.contrib import messages
from django.shortcuts import redirect, render

from .decorators import ROLES_VALIDOS, admin_login_required, requiere_rol, rol_sesion, sesion_activa
from .firebase_auth import (
	FirebaseAuthError,
	firestore_actualizar,
	firestore_consultar,
	firestore_eliminar,
	firestore_guardar,
	firestore_insertar,
	firestore_listar,
	firestore_perfil,
	firestore_publico_borrar,
	firestore_publico_guardar,
	firestore_publico_leer,
	sign_in,
	sign_up,
)
from .forms import ProductoForm
from .modelos import TABLA, Producto, con_comprador, nombre_categoria
from .supabase_client import get_supabase


def _guardar_sesion(request, sesion, rol=''):
	request.session['fb_idToken'] = sesion['idToken']
	request.session['fb_refreshToken'] = sesion['refreshToken']
	request.session['fb_localId'] = sesion['localId']
	request.session['fb_email'] = sesion['email']
	request.session['fb_rol'] = rol
	try:
		expira = int(sesion['expiresIn'])
	except (TypeError, ValueError):
		expira = 3600
	request.session['fb_expiresAt'] = time.time() + expira


def _auditar(request, accion, entidad, entidad_id, detalle):
	"""Registra una acción administrativa en la colección `bitacora` (Firestore).

	Lectura/escritura solo con el idToken del admin en sesión (reglas isAdmin).
	Es best-effort: un fallo de la bitácora nunca interrumpe la operación.
	"""
	try:
		id_token = request.session.get('fb_idToken')
		if not id_token:
			return
		firestore_insertar(id_token, 'bitacora', {
			'accion': accion,
			'entidad': entidad,
			'entidad_id': str(entidad_id or ''),
			'detalle': detalle,
			'usuario': request.session.get('fb_email', ''),
			'rol': request.session.get('fb_rol', ''),
			'creado_en': datetime.now(timezone.utc).isoformat(timespec='seconds'),
		})
	except Exception:
		pass


def login_view(request):
	if sesion_activa(request):
		return redirect('administracion:panel')

	if request.method == 'POST':
		email = request.POST.get('email', '').strip()
		password = request.POST.get('password', '')

		try:
			sesion = sign_in(email, password)
			perfil = firestore_perfil(sesion['idToken'], sesion['localId'])
			rol = (perfil or {}).get('rol') or ''
			if rol not in ROLES_VALIDOS:
				raise FirebaseAuthError(
					'La cuenta no tiene un rol asignado. '
					'Pide al administrador que te dé de alta en Usuarios.'
				)
			_guardar_sesion(request, sesion, rol)
			return redirect('administracion:panel')
		except FirebaseAuthError as exc:
			messages.error(request, exc.mensaje)

	return render(request, 'administracion/login.html')


@requiere_rol('admin')
def registro_view(request):
	"""Alta de cuentas nuevas: solo administradores, con rol elegible."""
	if request.method == 'POST':
		email = request.POST.get('email', '').strip()
		password = request.POST.get('password', '')
		confirmar = request.POST.get('confirmar', '')
		nombres = request.POST.get('nombres', '').strip()
		apellidos = request.POST.get('apellidos', '').strip()
		rol = request.POST.get('rol', 'vendedor')

		if not email:
			messages.error(request, 'El correo es obligatorio.')
		elif password != confirmar:
			messages.error(request, 'Las contraseñas no coinciden.')
		elif len(password) < 6:
			messages.error(request, 'La contraseña debe tener al menos 6 caracteres.')
		elif rol not in ROLES_VALIDOS:
			messages.error(request, 'Rol no válido.')
		else:
			try:
				sesion = sign_up(email, password)
			except FirebaseAuthError as exc:
				messages.error(request, exc.mensaje)
			else:
				try:
					firestore_guardar(request.session['fb_idToken'], sesion['localId'], {
						'email': email,
						'nombres': nombres,
						'apellidos': apellidos,
						'rol': rol,
						'creado_en': datetime.now(timezone.utc).isoformat(timespec='seconds'),
					})
				except FirebaseAuthError as exc:
					messages.error(
						request,
						'La cuenta se creó en Firebase, pero no se guardó el perfil: ' + exc.mensaje,
					)
				else:
					messages.success(request, f'Cuenta {email} creada con rol "{rol}".')
					_auditar(request, 'usuario.crear', 'usuarios', sesion['localId'],
						f'Cuenta {email} con rol "{rol}"')
				return redirect('administracion:usuarios')

	return render(request, 'administracion/registro.html', {'roles': ROLES_VALIDOS})


def logout_view(request):
	request.session.flush()
	return redirect('administracion:login')


@admin_login_required
def panel(request):
	return render(request, 'administracion/panel.html', {
		'email': request.session.get('fb_email', ''),
	})


def _guardar_imagen(archivo, imagen_actual=''):
	if not archivo:
		return imagen_actual
	archivo.seek(0)
	resultado = cloudinary.uploader.upload(
		archivo,
		folder='productos',
		unique_filename=True,
		resource_type='image',
		tags=['producto'],
	)
	return resultado['public_id']


def _borrar_imagen(public_id):
	if not public_id:
		return
	try:
		cloudinary.uploader.destroy(public_id, resource_type='image')
	except Exception:
		pass


def _obtener_producto(pid):
	filas = (
		get_supabase()
		.table(TABLA)
		.select('*, categorias(nombre)')
		.eq('id', pid)
		.limit(1)
		.execute()
		.data
	)
	return filas[0] if filas else None


def _categoria_id(nombre):
	"""Resuelve por nombre la categoría (FK) en la tabla categorias; la crea si falta."""
	nombre = (nombre or '').strip() or 'Sin categoría'
	sb = get_supabase()
	filas = (
		sb.table('categorias').select('id').eq('nombre', nombre).limit(1).execute().data
	)
	if filas:
		return filas[0]['id']
	creada = sb.table('categorias').insert({'nombre': nombre}).execute().data
	return creada[0]['id'] if creada else ''


@admin_login_required
def productos_lista(request):
	filas = (
		get_supabase()
		.table(TABLA)
		.select('*, categorias(nombre)')
		.order('creado_en')
		.execute()
		.data
	)
	return render(request, 'administracion/productos.html', {
		'productos': Producto.desde_filas(filas),
	})


@admin_login_required
def producto_crear(request):
	if request.method == 'POST':
		form = ProductoForm(request.POST, request.FILES)
		if form.is_valid():
			producto = Producto(
				nombre=form.cleaned_data['nombre'],
				precio=form.cleaned_data['precio'],
				talla=form.cleaned_data['talla'],
				stock=form.cleaned_data['stock'],
				categoria=form.cleaned_data['categoria'],
				descripcion=form.cleaned_data['descripcion'],
				imagen=_guardar_imagen(form.cleaned_data.get('imagen')),
			)
			datos = producto.a_fila()
			datos['categoria_id'] = _categoria_id(form.cleaned_data['categoria'])
			creado = get_supabase().table(TABLA).insert(datos).execute().data
			messages.success(request, f'Producto "{producto.nombre}" agregado correctamente.')
			_auditar(request, 'producto.crear', 'productos',
				creado[0].get('id', '') if creado else '',
				f'"{producto.nombre}" (stock {producto.stock})')
			return redirect('administracion:productos')
	else:
		form = ProductoForm()

	return render(request, 'administracion/producto_form.html', {
		'form': form,
		'modo': 'crear',
		'titulo': 'Agregar producto',
	})


@admin_login_required
def producto_editar(request, pid):
	fila = _obtener_producto(pid)
	if not fila:
		messages.error(request, 'El producto no existe.')
		return redirect('administracion:productos')

	if request.method == 'POST':
		form = ProductoForm(request.POST, request.FILES, initial={
			'talla': fila.get('talla', 'Única'),
			'categoria': nombre_categoria(fila),
		})
		if form.is_valid():
			imagen = _guardar_imagen(
				form.cleaned_data.get('imagen'),
				fila.get('imagen', ''),
			)
			if imagen != fila.get('imagen', ''):
				_borrar_imagen(fila.get('imagen', ''))
			datos = Producto(
				nombre=form.cleaned_data['nombre'],
				precio=form.cleaned_data['precio'],
				talla=form.cleaned_data['talla'],
				stock=form.cleaned_data['stock'],
				categoria=form.cleaned_data['categoria'],
				descripcion=form.cleaned_data['descripcion'],
				imagen=imagen,
			).a_fila()
			datos['categoria_id'] = _categoria_id(form.cleaned_data['categoria'])
			get_supabase().table(TABLA).update(datos).eq('id', pid).execute()
			messages.success(request, f'Producto "{datos["nombre"]}" actualizado correctamente.')
			_auditar(request, 'producto.editar', 'productos', pid, f'"{datos["nombre"]}"')
			return redirect('administracion:productos')
	else:
		form = ProductoForm(initial={
			'nombre': fila.get('nombre', ''),
			'precio': fila.get('precio', ''),
			'talla': fila.get('talla', 'Única'),
			'stock': fila.get('stock', 0),
			'categoria': nombre_categoria(fila),
			'descripcion': fila.get('descripcion', ''),
		})

	return render(request, 'administracion/producto_form.html', {
		'form': form,
		'modo': 'editar',
		'titulo': 'Editar producto',
		'producto': Producto.desde_fila(fila),
	})


@admin_login_required
def producto_eliminar(request, pid):
	fila = _obtener_producto(pid)
	if not fila:
		messages.error(request, 'El producto no existe.')
		return redirect('administracion:productos')

	if request.method == 'POST':
		get_supabase().table(TABLA).delete().eq('id', pid).execute()
		_borrar_imagen(fila.get('imagen', ''))
		messages.success(request, f'Producto "{fila.get("nombre")}" eliminado correctamente.')
		_auditar(request, 'producto.eliminar', 'productos', pid, f'"{fila.get("nombre")}"')
		return redirect('administracion:productos')

	return render(request, 'administracion/producto_eliminar.html', {
		'producto': Producto.desde_fila(fila),
	})


@requiere_rol('admin')
def usuarios_lista(request):
	usuarios = firestore_listar(request.session['fb_idToken'])
	usuarios.sort(key=lambda u: (u.get('email') or '').lower())
	return render(request, 'administracion/usuarios.html', {
		'usuarios': usuarios,
		'roles': ROLES_VALIDOS,
	})


@requiere_rol('admin')
def usuario_cambiar_rol(request, uid):
	if request.method != 'POST':
		return redirect('administracion:usuarios')
	rol = request.POST.get('rol', '')
	if rol not in ROLES_VALIDOS:
		messages.error(request, 'Rol no válido.')
	else:
		try:
			firestore_actualizar(request.session['fb_idToken'], uid, {'rol': rol})
		except FirebaseAuthError as exc:
			messages.error(request, exc.mensaje)
		else:
			messages.success(request, f'Rol actualizado a "{rol}". (Aplica la próxima vez que inicie sesión.)')
			_auditar(request, 'usuario.cambiar-rol', 'usuarios', uid, f'Nuevo rol "{rol}"')
	return redirect('administracion:usuarios')


@requiere_rol('admin')
def usuario_eliminar(request, uid):
	if request.method != 'POST':
		return redirect('administracion:usuarios')
	try:
		firestore_eliminar(request.session['fb_idToken'], uid)
	except FirebaseAuthError as exc:
		messages.error(request, exc.mensaje)
	else:
		messages.success(request, 'Perfil eliminado: esa cuenta ya no puede entrar al panel.')
		_auditar(request, 'usuario.eliminar', 'usuarios', uid, 'Perfil dado de baja')
	return redirect('administracion:usuarios')


@requiere_rol('admin')
def bitacora_lista(request):
	"""Bitácora de auditoría: colección `bitacora` en Firestore (solo admin)."""
	try:
		entradas = firestore_consultar(request.session['fb_idToken'], 'bitacora')
	except FirebaseAuthError as exc:
		messages.error(request, 'No se pudo leer la bitácora: ' + exc.mensaje)
		entradas = []
	return render(request, 'administracion/bitacora.html', {'entradas': entradas})


def _obtener_venta(vid):
	filas = (
		get_supabase()
		.table('ventas')
		.select('*, clientes(*)')
		.eq('id', str(vid))
		.limit(1)
		.execute()
		.data
	)
	return con_comprador(filas[0]) if filas else None


@admin_login_required
def ventas_lista(request):
	filas = (
		get_supabase()
		.table('ventas')
		.select('*, clientes(*)')
		.order('creado_en', desc=True)
		.execute()
		.data
	)
	ventas = [con_comprador(f) for f in filas]
	return render(request, 'administracion/ventas.html', {'ventas': ventas})


@admin_login_required
def venta_detalle(request, vid):
	venta = _obtener_venta(vid)
	if not venta:
		messages.error(request, 'La venta no existe.')
		return redirect('administracion:ventas')

	detalles = []
	if venta.get('detalle'):
		try:
			doc = firestore_publico_leer('detalles', venta['detalle'])
			detalles = (doc or {}).get('productos') or []
		except FirebaseAuthError:
			detalles = []

	return render(request, 'administracion/venta_detalle.html', {
		'venta': venta,
		'detalles': detalles,
		'puede_editar': rol_sesion(request) == 'admin',
	})


@requiere_rol('admin')
def venta_editar(request, vid):
	venta = _obtener_venta(vid)
	if not venta:
		messages.error(request, 'La venta no existe.')
		return redirect('administracion:ventas')

	if request.method == 'POST':
		nombres = request.POST.get('nombres', '').strip()
		apellidos = request.POST.get('apellidos', '').strip()
		direccion = request.POST.get('direccion', '').strip()
		if not nombres or not apellidos or not direccion:
			messages.error(request, 'Nombres, apellidos y dirección son obligatorios.')
		else:
			cliente = venta.get('clientes') or {}
			if not isinstance(cliente, dict) or not cliente.get('id'):
				messages.error(request, 'La venta no tiene un cliente asociado.')
			else:
				get_supabase().table('clientes').update({
					'nombres': nombres,
					'apellidos': apellidos,
					'direccion': direccion,
				}).eq('id', cliente['id']).execute()
				messages.success(request, 'Datos del comprador actualizados.')
				_auditar(request, 'venta.editar-comprador', 'ventas', vid, f'{nombres} {apellidos}')
				return redirect('administracion:venta_detalle', vid)

	return render(request, 'administracion/venta_editar.html', {'venta': venta})


def _catalogo_productos():
	filas = (
		get_supabase()
		.table(TABLA)
		.select('id, nombre, precio')
		.order('nombre')
		.execute()
		.data
	)
	return filas


def _procesar_lineas_detalle(post, doc_productos):
	"""Construye las líneas del detalle desde el POST. Devuelve (lineas, error)."""
	nombres = {str(p.get('producto_id')): p.get('nombre', '') for p in doc_productos}
	lineas = []
	pids = post.getlist('pid')
	precios = post.getlist('precio')
	cantidades = post.getlist('cantidad')
	eliminar = set(post.getlist('eliminar'))

	for i, pid in enumerate(pids):
		if str(i) in eliminar:
			continue
		try:
			precio = Decimal(precios[i].replace(',', '.') or '0')
			cantidad = int(cantidades[i])
		except (IndexError, ValueError):
			return None, 'Revisa los precios y cantidades ingresados.'
		if precio < 0 or cantidad < 1:
			return None, 'Los precios no pueden ser negativos y las cantidades deben ser al menos 1.'
		lineas.append({
			'producto_id': pid,
			'nombre': nombres.get(pid, ''),
			'precio': precio,
			'cantidad': cantidad,
			'subtotal': precio * cantidad,
		})

	nuevo_pid = post.get('nuevo_producto', '').strip()
	if nuevo_pid:
		try:
			cantidad = int(post.get('nuevo_cantidad') or 0)
		except ValueError:
			return None, 'La cantidad del producto nuevo no es válida.'
		filas = (
			get_supabase()
			.table(TABLA)
			.select('id, nombre, precio')
			.eq('id', nuevo_pid)
			.limit(1)
			.execute()
			.data
		)
		if not filas:
			return None, 'El producto seleccionado no existe.'
		precio_txt = post.get('nuevo_precio', '').strip().replace(',', '.')
		try:
			precio = Decimal(precio_txt) if precio_txt else Decimal(str(filas[0]['precio']))
		except ValueError:
			return None, 'El precio del producto nuevo no es válido.'
		if precio < 0 or cantidad < 1:
			return None, 'Los precios no pueden ser negativos y las cantidades deben ser al menos 1.'
		lineas.append({
			'producto_id': nuevo_pid,
			'nombre': filas[0]['nombre'],
			'precio': precio,
			'cantidad': cantidad,
			'subtotal': precio * cantidad,
		})

	if not lineas:
		return None, 'La venta debe tener al menos un producto.'
	return lineas, None


@requiere_rol('admin')
def venta_detalle_editar(request, vid):
	venta = _obtener_venta(vid)
	if not venta:
		messages.error(request, 'La venta no existe.')
		return redirect('administracion:ventas')
	if not venta.get('detalle'):
		messages.error(request, 'Esta venta no tiene detalle en Firestore para editar.')
		return redirect('administracion:venta_detalle', vid)

	try:
		doc = firestore_publico_leer('detalles', venta['detalle'])
	except FirebaseAuthError as exc:
		messages.error(request, 'No se pudo leer el detalle: ' + exc.mensaje)
		return redirect('administracion:venta_detalle', vid)
	if not doc:
		messages.error(request, 'El documento del detalle ya no existe.')
		return redirect('administracion:venta_detalle', vid)

	doc_productos = doc.get('productos') or []

	if request.method == 'POST':
		lineas, error = _procesar_lineas_detalle(request.POST, doc_productos)
		if error:
			messages.error(request, error)
			return redirect('administracion:venta_detalle_editar', vid)

		total = sum((l['subtotal'] for l in lineas), Decimal('0'))
		try:
			firestore_publico_guardar('detalles', venta['detalle'], {
				'venta_id': doc.get('venta_id', str(venta['id'])),
				'creado_en': doc.get('creado_en', ''),
				'total': float(total),
				'productos': [
					{
						'producto_id': l['producto_id'],
						'nombre': l['nombre'],
						'precio': float(l['precio']),
						'cantidad': l['cantidad'],
						'subtotal': float(l['subtotal']),
					}
					for l in lineas
				],
			})
			get_supabase().table('ventas').update({'total': float(total)}).eq(
				'id', str(vid)
			).execute()
		except FirebaseAuthError as exc:
			messages.error(request, 'No se pudo guardar el detalle: ' + exc.mensaje)
			return redirect('administracion:venta_detalle_editar', vid)

		messages.success(request, f'Detalle actualizado. Nuevo total: ${total:.2f}.')
		_auditar(request, 'venta.editar-detalle', 'ventas', vid,
			f'{len(lineas)} producto(s), total ${total:.2f}')
		return redirect('administracion:venta_detalle', vid)

	return render(request, 'administracion/venta_detalle_editar.html', {
		'venta': venta,
		'lineas': doc_productos,
		'productos_catalogo': _catalogo_productos(),
	})


@requiere_rol('admin')
def venta_eliminar(request, vid):
	venta = _obtener_venta(vid)
	if not venta:
		messages.error(request, 'La venta no existe.')
		return redirect('administracion:ventas')

	if request.method == 'POST':
		if venta.get('detalle'):
			try:
				firestore_publico_borrar('detalles', venta['detalle'])
			except FirebaseAuthError as exc:
				messages.error(
					request,
					'No se pudo eliminar el detalle en Firestore: ' + exc.mensaje,
				)
				return redirect('administracion:venta_eliminar', vid)
		try:
			get_supabase().table('ventas').delete().eq('id', str(vid)).execute()
		except Exception:
			messages.error(request, 'No se pudo eliminar la venta.')
			return redirect('administracion:venta_eliminar', vid)

		cliente = venta.get('clientes') or {}
		if isinstance(cliente, dict) and cliente.get('id'):
			try:
				usos = (
					get_supabase()
					.table('ventas')
					.select('id')
					.eq('cliente_id', cliente['id'])
					.limit(1)
					.execute()
					.data
				)
				if not usos:
					get_supabase().table('clientes').delete().eq(
						'id', cliente['id']
					).execute()
			except Exception:
				pass

		messages.success(request, 'Venta eliminada junto con su detalle.')
		_auditar(request, 'venta.eliminar', 'ventas', vid,
			f'Total ${float(venta.get("total") or 0):.2f}')
		return redirect('administracion:ventas')

	return render(request, 'administracion/venta_eliminar.html', {'venta': venta})
