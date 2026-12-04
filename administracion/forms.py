from django import forms

TALLAS = ['Única', 'XS', 'S', 'M', 'L', 'XL', 'XXL']

CATEGORIAS = [
	'Camisetas',
	'Playeras',
	'Camisas',
	'Pantalones',
	'Jeans',
	'Shorts',
	'Vestidos',
	'Faldas',
	'Chaquetas',
	'Sudaderas',
	'Abrigos',
	'Zapatos',
	'Accesorios',
	'Ropa deportiva',
	'Otro',
]


class ProductoForm(forms.Form):
	nombre = forms.CharField(
		label='Nombre',
		max_length=200,
		widget=forms.TextInput(attrs={'placeholder': 'Ej. Camiseta básica'}),
	)
	precio = forms.DecimalField(
		label='Precio',
		max_digits=10,
		decimal_places=2,
		min_value=0,
		widget=forms.NumberInput(attrs={'step': '0.01', 'min': '0'}),
	)
	talla = forms.ChoiceField(
		label='Talla',
		required=False,
		initial='Única',
		choices=[('', '—')] + [(t, t) for t in TALLAS],
	)
	stock = forms.IntegerField(
		label='Stock',
		min_value=0,
		initial=0,
	)
	categoria = forms.ChoiceField(
		label='Categoría',
		required=False,
		choices=[('', '—')] + [(c, c) for c in CATEGORIAS],
	)
	descripcion = forms.CharField(
		label='Descripción',
		required=False,
		widget=forms.Textarea(attrs={'rows': 4, 'placeholder': 'Detalles del producto...'}),
	)
	imagen = forms.ImageField(
		label='Imagen',
		required=False,
		widget=forms.ClearableFileInput(attrs={'accept': 'image/*'}),
	)

	def __init__(self, *args, **kwargs):
		super().__init__(*args, **kwargs)
		for campo in ('talla', 'categoria'):
			valor = str(self.initial.get(campo) or '').strip()
			if valor and valor not in [v for v, _ in self.fields[campo].choices]:
				choices = list(self.fields[campo].choices)
				choices.insert(1, (valor, valor))
				self.fields[campo].choices = choices

	def clean_talla(self):
		talla = (self.cleaned_data.get('talla') or '').strip()
		return talla or 'Única'
