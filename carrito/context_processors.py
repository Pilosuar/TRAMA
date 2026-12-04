from . import cart


def contador_carrito(request):
	return {'CARRITO_CONTADOR': cart.contador(request)}
