from django.urls import path

from . import views

app_name = 'administracion'

urlpatterns = [
	path('login/', views.login_view, name='login'),
	path('registro/', views.registro_view, name='registro'),
	path('logout/', views.logout_view, name='logout'),
	path('', views.panel, name='panel'),
	path('productos/', views.productos_lista, name='productos'),
	path('productos/crear/', views.producto_crear, name='producto_crear'),
	path('productos/<str:pid>/editar/', views.producto_editar, name='producto_editar'),
	path('productos/<str:pid>/eliminar/', views.producto_eliminar, name='producto_eliminar'),
	path('usuarios/', views.usuarios_lista, name='usuarios'),
	path('usuarios/<str:uid>/rol/', views.usuario_cambiar_rol, name='usuario_cambiar_rol'),
	path('usuarios/<str:uid>/eliminar/', views.usuario_eliminar, name='usuario_eliminar'),
	path('bitacora/', views.bitacora_lista, name='bitacora'),
	path('ventas/', views.ventas_lista, name='ventas'),
	path('ventas/<str:vid>/', views.venta_detalle, name='venta_detalle'),
	path('ventas/<str:vid>/editar/', views.venta_editar, name='venta_editar'),
	path('ventas/<str:vid>/detalle/editar/', views.venta_detalle_editar, name='venta_detalle_editar'),
	path('ventas/<str:vid>/eliminar/', views.venta_eliminar, name='venta_eliminar'),
]
