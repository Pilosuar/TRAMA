from django.urls import path

from . import views

app_name = 'carrito'

urlpatterns = [
	path('', views.carrito_ver, name='ver'),
	path('agregar/<str:pid>/', views.carrito_agregar, name='agregar'),
	path('actualizar/<str:pid>/', views.carrito_actualizar, name='actualizar'),
	path('eliminar/<str:pid>/', views.carrito_eliminar, name='eliminar'),
	path('vaciar/', views.carrito_vaciar, name='vaciar'),
	path('pago/', views.carrito_pago, name='pago'),
	path('confirmacion/<str:vid>/', views.carrito_confirmacion, name='confirmacion'),
]
