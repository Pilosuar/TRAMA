import os

from django.conf import settings


def static_version(request):
    def _v(nombre):
        ruta = os.path.join(settings.BASE_DIR, 'static', 'css', nombre)
        try:
            return int(os.path.getmtime(ruta))
        except OSError:
            return 0

    return {
        'INDEX_CSS_VERSION': _v('index.css'),
        'ADMIN_CSS_VERSION': _v('admin.css'),
    }
