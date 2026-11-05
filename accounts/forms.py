"""Forms for account authentication and brokerage onboarding."""

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Brokerage
from .validators import normalize_cnpj, validate_cnpj

User = get_user_model()


class EmailAuthenticationForm(AuthenticationForm):
    """Django's native credentials form with an email-appropriate input."""

    def __init__(self, request=None, *args, **kwargs):
        """Configure the authentication form to accept an email address."""
        super().__init__(request, *args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-control'
        self.fields['username'].label = 'Email'
        self.fields['username'].widget = forms.EmailInput(
            attrs={
                'class': 'form-control',
                'autocomplete': 'email',
                'autofocus': True,
            }
        )


class SignupForm(forms.Form):
    """Validate signup data and create a brokerage with its owner account."""

    full_name = forms.CharField(
        label='Seu nome completo',
        max_length=150,
        widget=forms.TextInput(attrs={'autocomplete': 'name'}),
    )
    email = forms.EmailField(
        label='Email de acesso',
        widget=forms.EmailInput(attrs={'autocomplete': 'email'}),
    )
    brokerage_name = forms.CharField(
        label='Razão social da corretora',
        max_length=200,
    )
    brokerage_cnpj = forms.CharField(
        label='CNPJ da corretora',
        max_length=18,
        help_text='Informe o CNPJ de 14 caracteres, com ou sem pontuação.',
        widget=forms.TextInput(
            attrs={'autocomplete': 'off', 'inputmode': 'text'}
        ),
    )
    trade_name = forms.CharField(
        label='Nome fantasia', max_length=200, required=False
    )
    brokerage_email = forms.EmailField(
        label='Email da corretora',
        required=False,
        widget=forms.EmailInput(attrs={'autocomplete': 'email'}),
    )
    phone = forms.CharField(label='Telefone', max_length=30, required=False)
    address = forms.CharField(
        label='Endereço da corretora',
        required=False,
        widget=forms.Textarea(
            attrs={'rows': 2, 'autocomplete': 'street-address'}
        ),
    )
    password1 = forms.CharField(
        label='Senha',
        strip=False,
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
    )
    password2 = forms.CharField(
        label='Confirme a senha',
        strip=False,
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
    )

    def __init__(self, *args, **kwargs):
        """Apply shared input styling to every signup field."""
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-control'

    def clean_full_name(self):
        """Trim whitespace around the submitted full name."""
        return self.cleaned_data['full_name'].strip()

    def clean_email(self):
        """Normalize the email and reject an existing account address."""
        email = User.objects.normalize_email(self.cleaned_data['email'])
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError('Já existe uma conta com este email.')
        return email

    def clean_brokerage_name(self):
        """Trim whitespace around the submitted brokerage legal name."""
        return self.cleaned_data['brokerage_name'].strip()

    def clean_brokerage_cnpj(self):
        """Normalize the brokerage CNPJ and check its uniqueness."""
        cnpj = normalize_cnpj(self.cleaned_data['brokerage_cnpj'])
        validate_cnpj(cnpj)
        if Brokerage.objects.filter(cnpj=cnpj).exists():
            raise ValidationError(
                'Já existe uma corretora cadastrada com este CNPJ.'
            )
        return cnpj

    def clean(self):
        """Validate password confirmation and apply Django password rules."""
        cleaned_data = super().clean()
        password1 = cleaned_data.get('password1')
        password2 = cleaned_data.get('password2')

        if password1 and password2 and password1 != password2:
            self.add_error('password2', 'As senhas informadas não são iguais.')
            return cleaned_data

        if password1:
            user = User(
                email=cleaned_data.get('email', ''),
                full_name=cleaned_data.get('full_name', ''),
            )
            try:
                validate_password(password1, user=user)
            except ValidationError as error:
                self.add_error('password1', error)

        return cleaned_data

    @transaction.atomic
    def save(self):
        """Create the brokerage and owner together or roll back both."""
        if not self.is_valid():
            raise ValueError(
                'Não é possível criar uma conta com um formulário inválido.'
            )

        data = self.cleaned_data
        brokerage = Brokerage.objects.create(
            name=data['brokerage_name'],
            cnpj=data['brokerage_cnpj'],
            trade_name=data.get('trade_name', '').strip(),
            email=data.get('brokerage_email', '').strip(),
            phone=data.get('phone', '').strip(),
            address=data.get('address', '').strip(),
        )
        return User.objects.create_user(
            email=data['email'],
            full_name=data['full_name'],
            password=data['password1'],
            brokerage=brokerage,
            role=User.Role.OWNER,
        )
