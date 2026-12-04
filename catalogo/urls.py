from django.urls import path
from . import views

app_name = 'catalogo'

urlpatterns = [
	path('', views.principal, name='index'),
	path('tienda/', views.shop_main, name='shop_main'),
	path('tienda/producto/<str:pid>/', views.producto_detalle, name='producto_detalle'),
]
