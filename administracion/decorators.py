import time
from functools import wraps

from django.shortcuts import redirect, render

ROLES_VALIDOS = ('admin', 'vendedor')


def sesion_activa(request):
	"""True si hay sesión de Firebase válida (token presente y sin expirar)."""
	expira = request.session.get('fb_expiresAt', 0)
	return bool(request.session.get('fb_idToken')) and expira > time.time()


def rol_sesion(request):
	"""Rol guardado en la sesión al iniciar (admin | vendedor | '')."""
	return request.session.get('fb_rol', '')


def requiere_rol(*roles):
	"""Exige sesión de Firebase activa con uno de los roles indicados.

	Sin sesión -> login. Sesión sin rol válido -> denegado (deny-by-default).
	"""
	def decorador(view_func):
		@wraps(view_func)
		def wrapper(request, *args, **kwargs):
			if not sesion_activa(request):
				return redirect('administracion:login')
			if rol_sesion(request) not in roles:
				return render(request, 'administracion/denegado.html', status=403)
			return view_func(request, *args, **kwargs)
		return wrapper
	return decorador


def admin_login_required(view_func):
	"""Acceso al panel para cualquier rol válido (admin o vendedor)."""
	return requiere_rol(*ROLES_VALIDOS)(view_func)
