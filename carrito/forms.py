import re
from datetime import date

from django import forms
from django.core.exceptions import ValidationError


class PagoForm(forms.Form):
	nombres = forms.CharField(
		label='Nombres',
		max_length=100,
		widget=forms.TextInput(attrs={
			'class': 'form-input', 'placeholder': 'Ej. María Elena', 'autocomplete': 'given-name',}),)
	apellidos = forms.CharField(
		label='Apellidos',
		max_length=100,
		widget=forms.TextInput(attrs={
			'class': 'form-input', 'placeholder': 'Ej. López García', 'autocomplete': 'family-name'}),)
	direccion = forms.CharField(
		label='Dirección de entrega',
		widget=forms.Textarea(attrs={
			'class': 'form-input', 'rows': 3, 'placeholder': 'Calle, número, colonia, ciudad, código postal', 'autocomplete': 'street-address'}),
	)
	tarjeta_numero = forms.CharField(
		label='Número de tarjeta',
		max_length=19,
		widget=forms.TextInput(attrs={
			'class': 'form-input',
			'placeholder': '4242 4242 4242 4242',
			'inputmode': 'numeric',
			'autocomplete': 'cc-number',
		}),
	)
	tarjeta_vencimiento = forms.CharField(
		label='Vencimiento (MM/AA)',
		max_length=5,
		widget=forms.TextInput(attrs={
			'class': 'form-input', 'placeholder': 'MM/AA', 'inputmode': 'numeric', 'autocomplete': 'cc-exp'}),
	)
	tarjeta_cvv = forms.CharField(
		label='CVV',
		max_length=4,
		widget=forms.TextInput(attrs={
			'class': 'form-input', 'placeholder': '123', 'inputmode': 'numeric', 'autocomplete': 'cc-csc'}),
	)

	def __init__(self, *args, **kwargs):
		super().__init__(*args, **kwargs)
		for campo in self.fields.values():
			campo.error_messages['required'] = 'Este campo es obligatorio.'
			campo.error_messages['max_length'] = 'El valor es demasiado largo.'

	def clean_nombres(self):
		valor = (self.cleaned_data.get('nombres') or '').strip()
		if len(valor) < 2:
			raise ValidationError('Ingresa tus nombres (mínimo 2 caracteres).')
		if not re.fullmatch(r"[A-Za-zÁÉÍÓÚÑáéíóúñ' .]+", valor):
			raise ValidationError('Los nombres solo pueden contener letras.')
		return valor

	def clean_apellidos(self):
		valor = (self.cleaned_data.get('apellidos') or '').strip()
		if len(valor) < 2:
			raise ValidationError('Ingresa tus apellidos (mínimo 2 caracteres).')
		if not re.fullmatch(r"[A-Za-zÁÉÍÓÚÑáéíóúñ' .]+", valor):
			raise ValidationError('Los apellidos solo pueden contener letras.')
		return valor

	def clean_direccion(self):
		valor = (self.cleaned_data.get('direccion') or '').strip()
		if len(valor) < 5:
			raise ValidationError('Ingresa una dirección completa (mínimo 5 caracteres).')
		return valor

	def clean_tarjeta_numero(self):
		valor = (self.cleaned_data.get('tarjeta_numero') or '').strip()
		solo_digitos = re.sub(r'[\s-]', '', valor)
		if not solo_digitos.isdigit() or len(solo_digitos) != 16:
			raise ValidationError('El número de tarjeta debe tener 16 dígitos.')
		return solo_digitos

	def clean_tarjeta_vencimiento(self):
		valor = (self.cleaned_data.get('tarjeta_vencimiento') or '').strip()
		match = re.fullmatch(r'(\d{2})\s*/\s*(\d{2})', valor)
		if not match:
			raise ValidationError('Usa el formato MM/AA, p. ej. 12/28.')
		mes, anio = int(match.group(1)), int(match.group(2))
		if not 1 <= mes <= 12:
			raise ValidationError('El mes debe estar entre 01 y 12.')
		hoy = date.today()
		ultimo_dia = (
			date(2000 + anio + 1, 1, 1) if mes == 12 else date(2000 + anio, mes + 1, 1)
		)
		if ultimo_dia <= hoy:
			raise ValidationError('La tarjeta está vencida.')
		return f'{mes:02d}/{anio:02d}'

	def clean_tarjeta_cvv(self):
		valor = (self.cleaned_data.get('tarjeta_cvv') or '').strip()
		if not valor.isdigit() or not 3 <= len(valor) <= 4:
			raise ValidationError('El CVV debe tener 3 o 4 dígitos.')
		return valor

	@property
	def ultimos_cuatro(self):
		"""Últimos 4 dígitos de la tarjeta (nunca se guarda el número completo)."""
		return (self.cleaned_data.get('tarjeta_numero') or '')[-4:]
