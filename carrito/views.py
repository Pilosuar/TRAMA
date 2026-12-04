import uuid
from datetime import datetime, timezone
from decimal import Decimal

from django.contrib import messages
from django.shortcuts import redirect, render

from administracion.firebase_auth import (
	FirebaseAuthError,
	firestore_publico_borrar,
	firestore_publico_guardar,
	firestore_publico_leer,
)
from administracion.modelos import TABLA, con_comprador
from administracion.supabase_client import get_supabase

from . import cart
from .forms import PagoForm

TABLA_VENTAS = 'ventas'
COLECCION_DETALLES = 'detalles'


def _total(lineas):
	return sum((l['subtotal'] for l in lineas), Decimal('0'))


def carrito_ver(request):
	lineas = cart.items(request)
	return render(request, 'carrito/carrito.html', {'lineas': lineas, 'total': _total(lineas)})


def carrito_agregar(request, pid):
	if request.method != 'POST':
		return redirect('catalogo:producto_detalle', pid)
	nivel, texto = cart.agregar(request, pid, request.POST.get('cantidad', 1))
	getattr(messages, nivel)(request, texto)
	return redirect('catalogo:producto_detalle', pid)


def carrito_actualizar(request, pid):
	if request.method != 'POST':
		return redirect('carrito:ver')
	nivel, texto = cart.actualizar(request, pid, request.POST.get('cantidad', 0))
	getattr(messages, nivel)(request, texto)
	return redirect('carrito:ver')


def carrito_eliminar(request, pid):
	if request.method != 'POST':
		return redirect('carrito:ver')
	nivel, texto = cart.eliminar(request, pid)
	getattr(messages, nivel)(request, texto)
	return redirect('carrito:ver')


def carrito_vaciar(request):
	if request.method != 'POST':
		return redirect('carrito:ver')
	nivel, texto = cart.vaciar(request)
	getattr(messages, nivel)(request, texto)
	return redirect('carrito:ver')


def carrito_pago(request):
	lineas = cart.items(request)
	if not lineas:
		messages.error(request, 'Tu carrito está vacío.')
		return redirect('carrito:ver')

	total = _total(lineas)

	if request.method == 'POST':
		form = PagoForm(request.POST)
		if form.is_valid():
			visto = request.session.get('pago_total')
			lineas_nuevas = cart.items(request)
			total_nuevo = _total(lineas_nuevas)

			if not lineas_nuevas:
				messages.error(request, 'Los productos de tu carrito ya no están disponibles.')
				return redirect('carrito:ver')

			if visto is not None and Decimal(visto) != total_nuevo:
				request.session['pago_total'] = str(total_nuevo)
				messages.warning(
					request,
					'Los precios o la disponibilidad cambiaron; revisa el nuevo total y confirma de nuevo.',
				)
				return render(request, 'carrito/pago.html', {
					'form': form,
					'lineas': lineas_nuevas,
					'total': total_nuevo,
				})

			venta_id = str(uuid.uuid4())
			detalle_id = uuid.uuid4().hex
			cliente_id = str(uuid.uuid4())
			supabase = get_supabase()
			try:
				supabase.table('clientes').insert({
					'id': cliente_id,
					'nombres': form.cleaned_data['nombres'],
					'apellidos': form.cleaned_data['apellidos'],
					'direccion': form.cleaned_data['direccion'],
				}).execute()
				supabase.table(TABLA_VENTAS).insert({
					'id': venta_id,
					'cliente_id': cliente_id,
					'metodo_pago': 'tarjeta',
					'tarjeta_ultimos': form.ultimos_cuatro,
					'total': float(total_nuevo),
					'detalle': detalle_id,
				}).execute()
				firestore_publico_guardar(COLECCION_DETALLES, detalle_id, {
					'venta_id': venta_id,
					'creado_en': datetime.now(timezone.utc).isoformat(timespec='seconds'),
					'total': float(total_nuevo),
					'productos': [
						{
							'producto_id': str(l['producto'].id),
							'nombre': l['producto'].nombre,
							'precio': float(l['producto'].precio),
							'cantidad': int(l['cantidad']),
							'subtotal': float(l['subtotal']),
						}
						for l in lineas_nuevas
					],
				})
				for l in lineas_nuevas:
					stock_restante = max(0, l['producto'].stock - l['cantidad'])
					supabase.table(TABLA).update({'stock': stock_restante}).eq(
						'id', l['producto'].id
					).execute()
			except Exception:
				try:
					supabase.table(TABLA_VENTAS).delete().eq('id', venta_id).execute()
				except Exception:
					pass
				try:
					supabase.table('clientes').delete().eq('id', cliente_id).execute()
				except Exception:
					pass
				try:
					firestore_publico_borrar(COLECCION_DETALLES, detalle_id)
				except Exception:
					pass
				messages.error(
					request,
					'No se pudo procesar el pago. Intenta de nuevo más tarde.',
				)
				return render(request, 'carrito/pago.html', {
					'form': form,
					'lineas': lineas,
					'total': total,
				})

			request.session.pop('pago_total', None)
			cart.vaciar(request)
			return redirect('carrito:confirmacion', venta_id)

		return render(request, 'carrito/pago.html', {
			'form': form,
			'lineas': lineas,
			'total': total,
		})

	request.session['pago_total'] = str(total)
	return render(request, 'carrito/pago.html', {
		'form': PagoForm(),
		'lineas': lineas,
		'total': total,
	})


def carrito_confirmacion(request, vid):
	try:
		ventas = (
			get_supabase()
			.table(TABLA_VENTAS)
			.select('*, clientes(*)')
			.eq('id', str(vid))
			.limit(1)
			.execute()
			.data
		)
	except Exception:
		ventas = []

	if not ventas:
		return redirect('carrito:ver')

	venta = con_comprador(ventas[0])
	detalles = []
	if venta.get('detalle'):
		try:
			doc = firestore_publico_leer(COLECCION_DETALLES, venta['detalle'])
			detalles = (doc or {}).get('productos') or []
		except FirebaseAuthError:
			detalles = []

	return render(request, 'carrito/confirmacion.html', {
		'venta': venta,
		'detalles': detalles,
	})
