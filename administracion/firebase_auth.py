import base64
import json

import httpx

from django.conf import settings

AUTH_URL = 'https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword'
SIGNUP_URL = 'https://identitytoolkit.googleapis.com/v1/accounts:signUp'
FIRESTORE_BASE = 'https://firestore.googleapis.com/v1/projects/{pid}/databases/(default)/documents'

MENSAJES = {
	'EMAIL_NOT_FOUND': 'Correo o contraseña incorrectos.',
	'INVALID_PASSWORD': 'Correo o contraseña incorrectos.',
	'INVALID_LOGIN_CREDENTIALS': 'Correo o contraseña incorrectos.',
	'INVALID_EMAIL': 'El correo no es válido.',
	'USER_DISABLED': 'Este usuario está deshabilitado.',
	'OPERATION_NOT_ALLOWED': 'El proveedor de correo/contraseña no está habilitado en Firebase.',
	'TOO_MANY_ATTEMPTS_TRY_LATER': 'Demasiados intentos. Intenta más tarde.',
	'EMAIL_EXISTS': 'Ya existe una cuenta con ese correo.',
	'WEAK_PASSWORD': 'La contraseña debe tener al menos 6 caracteres.',
	'API key not valid. Please pass a valid API key.':
		'API key de Firebase inválida (revisa el archivo .env).',
}


class FirebaseAuthError(Exception):
	"""Error de autenticación contra Firebase."""

	def __init__(self, mensaje):
		self.mensaje = mensaje
		super().__init__(mensaje)


def _llamar(url, payload):
	try:
		respuesta = httpx.post(
			url,
			params={'key': settings.FIREBASE_API_KEY},
			json=payload,
			timeout=15,
		)
	except httpx.HTTPError as exc:
		raise FirebaseAuthError('No se pudo conectar con Firebase.') from exc

	datos = respuesta.json()
	if respuesta.status_code != 200:
		error = datos.get('error', {})
		mensaje = error.get('message', 'Error de autenticación.')
		codigo = mensaje.split(':')[0].strip()
		raise FirebaseAuthError(MENSAJES.get(codigo, MENSAJES.get(mensaje, mensaje)))

	return datos


def sign_in(email, password):
	"""Autentica contra Firebase y devuelve los tokens de la sesión."""
	datos = _llamar(AUTH_URL, {
		'email': email,
		'password': password,
		'returnSecureToken': True,
	})
	return {
		'idToken': datos.get('idToken', ''),
		'refreshToken': datos.get('refreshToken', ''),
		'localId': datos.get('localId', ''),
		'email': datos.get('email', email),
		'expiresIn': datos.get('expiresIn', ''),
	}


def sign_up(email, password):
	"""Crea un usuario nuevo en Firebase y devuelve los datos de sesión."""
	datos = _llamar(SIGNUP_URL, {
		'email': email,
		'password': password,
		'returnSecureToken': True,
	})
	return {
		'idToken': datos.get('idToken', ''),
		'refreshToken': datos.get('refreshToken', ''),
		'localId': datos.get('localId', ''),
		'email': datos.get('email', email),
		'expiresIn': datos.get('expiresIn', ''),
	}


def _proyecto_desde_token(id_token):
	"""Obtiene el project id de Firebase desde el idToken (iss = https://securetoken.google.com/<pid>)."""
	try:
		carga = id_token.split('.')[1]
		carga += '=' * (-len(carga) % 4)
		payload = json.loads(base64.urlsafe_b64decode(carga.encode('ascii')))
		pid = payload.get('iss', '').rstrip('/').rsplit('/', 1)[-1]
	except Exception as exc:
		raise FirebaseAuthError('No se pudo identificar el proyecto de Firebase.') from exc
	if not pid:
		raise FirebaseAuthError('No se pudo identificar el proyecto de Firebase.')
	return pid


def _firestore_llamar(pid, metodo, ruta, json_datos=None, params=None, ignorar_404=False, id_token=None):
	"""Llama a la API REST de Firestore (con idToken si se pasa; si no, solo API key)."""
	if not pid:
		raise FirebaseAuthError('Falta el project id de Firebase (FIREBASE_PROJECT_ID).')
	url = FIRESTORE_BASE.format(pid=pid) + ruta
	query = [('key', settings.FIREBASE_API_KEY)]
	if params:
		query.extend(params)
	headers = {'Authorization': 'Bearer ' + id_token} if id_token else {}
	try:
		respuesta = httpx.request(
			metodo,
			url,
			params=query,
			json=json_datos,
			headers=headers,
			timeout=15,
		)
	except httpx.HTTPError as exc:
		raise FirebaseAuthError('No se pudo conectar con Firestore.') from exc

	try:
		datos = respuesta.json() if respuesta.text else {}
	except ValueError:
		datos = {}
	if respuesta.status_code >= 400:
		error = datos.get('error', {})
		mensaje = error.get('message') or ('HTTP ' + str(respuesta.status_code))
		bajo = mensaje.lower()
		if 'ready state' in bajo or 'database does not exist' in bajo or 'no database' in bajo:
			raise FirebaseAuthError(
				'Firestore no está creada. Créala en la consola de Firebase (Firestore → Create database).'
			)
		if respuesta.status_code in (401, 403):
			raise FirebaseAuthError(
				'Firestore denegó el acceso. Revisa las reglas de seguridad (firebase/firestore.rules).'
			)
		if respuesta.status_code == 404 and ignorar_404:
			return None
		raise FirebaseAuthError('Firestore: ' + mensaje)
	return datos


def _firestore(id_token, metodo, ruta, json_datos=None, params=None, ignorar_404=False):
	"""Llamada a Firestore autenticada con el idToken del usuario."""
	return _firestore_llamar(
		_proyecto_desde_token(id_token), metodo, ruta,
		json_datos=json_datos, params=params, ignorar_404=ignorar_404, id_token=id_token,
	)


def _codificar(valor):
	if valor is None:
		return {'nullValue': None}
	if isinstance(valor, bool):
		return {'booleanValue': valor}
	if isinstance(valor, int):
		return {'integerValue': str(valor)}
	if isinstance(valor, float):
		return {'doubleValue': valor}
	if isinstance(valor, dict):
		return {'mapValue': {'fields': {k: _codificar(v) for k, v in valor.items()}}}
	if isinstance(valor, (list, tuple)):
		return {'arrayValue': {'values': [_codificar(v) for v in valor]}}
	return {'stringValue': str(valor)}


def _decodificar(dato):
	if not dato:
		return None
	if 'stringValue' in dato:
		return dato['stringValue']
	if 'integerValue' in dato:
		return int(dato['integerValue'])
	if 'doubleValue' in dato:
		return float(dato['doubleValue'])
	if 'booleanValue' in dato:
		return dato['booleanValue']
	if 'timestampValue' in dato:
		return dato['timestampValue']
	if 'mapValue' in dato:
		return {k: _decodificar(v) for k, v in dato['mapValue'].get('fields', {}).items()}
	if 'arrayValue' in dato:
		return [_decodificar(v) for v in dato['arrayValue'].get('values', [])]
	return None


def firestore_perfil(id_token, uid):
	"""Devuelve el perfil usuarios/{uid}, o None si no existe."""
	datos = _firestore(id_token, 'GET', '/usuarios/' + uid, ignorar_404=True)
	if not datos:
		return None
	return {k: _decodificar(v) for k, v in datos.get('fields', {}).items()}


def firestore_guardar(id_token, uid, campos):
	"""Crea el perfil usuarios/{uid}; si ya existe, lo reemplaza por completo."""
	cuerpo = {'fields': {k: _codificar(v) for k, v in campos.items()}}
	try:
		_firestore(id_token, 'POST', '/usuarios', json_datos=cuerpo,
			params=[('documentId', uid)])
	except FirebaseAuthError as exc:
		if 'already exists' in str(exc).lower():
			_firestore(id_token, 'PATCH', '/usuarios/' + uid, json_datos=cuerpo)
		else:
			raise


def firestore_actualizar(id_token, uid, campos):
	"""Actualiza solo los campos indicados (merge)."""
	params = [('updateMask.fieldPaths', k) for k in campos]
	_firestore(id_token, 'PATCH', '/usuarios/' + uid, json_datos={
		'fields': {k: _codificar(v) for k, v in campos.items()},
	}, params=params)


def firestore_eliminar(id_token, uid):
	"""Elimina el perfil usuarios/{uid} (si existe)."""
	_firestore(id_token, 'DELETE', '/usuarios/' + uid, ignorar_404=True)


def firestore_listar(id_token):
	"""Devuelve todos los perfiles de la colección usuarios."""
	datos = _firestore(id_token, 'GET', '/usuarios', params=[('pageSize', '1000')]) or {}
	filas = []
	for doc in datos.get('documents', []):
		uid = doc.get('name', '').rstrip('/').rsplit('/', 1)[-1]
		fila = {k: _decodificar(v) for k, v in doc.get('fields', {}).items()}
		fila['uid'] = uid
		filas.append(fila)
	return filas


def firestore_insertar(id_token, coleccion, campos):
	"""Crea un documento con ID automático en `coleccion` (con idToken)."""
	cuerpo = {'fields': {k: _codificar(v) for k, v in campos.items()}}
	return _firestore(id_token, 'POST', '/' + coleccion, json_datos=cuerpo)


def firestore_consultar(id_token, coleccion, campo_orden='creado_en', limite=200):
	"""Lista documentos de una colección ordenados por campo (más recientes primero)."""
	cuerpo = {
		'structuredQuery': {
			'from': [{'collectionId': coleccion}],
			'orderBy': [{'field': {'fieldPath': campo_orden}, 'direction': 'DESCENDING'}],
			'limit': limite,
		},
	}
	datos = _firestore(id_token, 'POST', ':runQuery', json_datos=cuerpo) or []
	filas = []
	for item in datos:
		doc = item.get('document')
		if not doc:
			continue
		doc_id = doc.get('name', '').rstrip('/').rsplit('/', 1)[-1]
		fila = {k: _decodificar(v) for k, v in doc.get('fields', {}).items()}
		fila['id'] = doc_id
		filas.append(fila)
	return filas


def firestore_publico_guardar(coleccion, doc_id, campos):
	"""Crea o reemplaza un documento SIN sesión (solo API key).

	Requiere reglas abiertas en esa colección (el checkout es anónimo).
	"""
	cuerpo = {'fields': {k: _codificar(v) for k, v in campos.items()}}
	try:
		_firestore_llamar(
			settings.FIREBASE_PROJECT_ID, 'POST', '/' + coleccion,
			json_datos=cuerpo, params=[('documentId', doc_id)],
		)
	except FirebaseAuthError as exc:
		if 'already exists' in str(exc).lower():
			_firestore_llamar(
				settings.FIREBASE_PROJECT_ID, 'PATCH', '/' + coleccion + '/' + doc_id,
				json_datos=cuerpo,
			)
		else:
			raise


def firestore_publico_leer(coleccion, doc_id):
	"""Lee un documento SIN sesión; None si no existe."""
	datos = _firestore_llamar(
		settings.FIREBASE_PROJECT_ID, 'GET', '/' + coleccion + '/' + doc_id,
		ignorar_404=True,
	)
	if not datos:
		return None
	return {k: _decodificar(v) for k, v in datos.get('fields', {}).items()}


def firestore_publico_borrar(coleccion, doc_id):
	"""Elimina un documento SIN sesión (si existe)."""
	_firestore_llamar(
		settings.FIREBASE_PROJECT_ID, 'DELETE', '/' + coleccion + '/' + doc_id,
		ignorar_404=True,
	)
