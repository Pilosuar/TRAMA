from functools import lru_cache

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from supabase import Client, create_client


@lru_cache(maxsize=1)
def get_supabase() -> Client:
	"""Cliente singleton de Supabase con la service key (bypasa RLS).

	La clave publishable NO se usa: las políticas RLS la mantienen
	restringida al catálogo público; todo lo demás pasa por aquí.
	"""
	if not settings.SUPABASE_SERVICE_KEY:
		raise ImproperlyConfigured(
			'Falta SUPABASE_SERVICE_KEY en .env '
			'(Supabase -> Project Settings -> API Keys -> sb_secret_...)'
		)
	return create_client(settings.SUPABASE_URL, settings.SUPABASE_SERVICE_KEY)
