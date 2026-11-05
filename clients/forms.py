"""Validation and presentation rules for client create and edit forms."""

from django import forms

from .models import Client, normalize_document


class ClientForm(forms.ModelForm):
    """Validate client identity fields and configure their input widgets."""

    class Meta:
        model = Client
        fields = (
            'client_type',
            'name',
            'document',
            'email',
            'phone',
            'birthdate',
            'address',
            'notes',
        )
        widgets = {
            'client_type': forms.Select(attrs={'class': 'form-select'}),
            'document': forms.TextInput(
                attrs={'autocomplete': 'off', 'inputmode': 'numeric'}
            ),
            'email': forms.EmailInput(attrs={'autocomplete': 'email'}),
            'phone': forms.TextInput(attrs={'autocomplete': 'tel'}),
            'birthdate': forms.DateInput(
                attrs={'type': 'date', 'autocomplete': 'bday'}
            ),
            'address': forms.Textarea(
                attrs={'rows': 3, 'autocomplete': 'street-address'}
            ),
            'notes': forms.Textarea(attrs={'rows': 4}),
        }
        labels = {
            'client_type': 'Tipo de cliente',
            'name': 'Nome / razão social',
            'document': 'CPF / CNPJ',
            'email': 'Email',
            'phone': 'Telefone',
            'birthdate': 'Data de nascimento',
            'address': 'Endereço',
            'notes': 'Observações',
        }
        help_texts = {
            'document': (
                'Informe um CPF para pessoa física ou CNPJ para pessoa jurídica.'
            ),
            'birthdate': 'Preencha quando se tratar de pessoa física.',
        }

    def __init__(self, *args, **kwargs):
        """Apply form-control classes and browser autocomplete hints."""
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if name == 'client_type':
                continue
            field.widget.attrs['class'] = 'form-control'
        self.fields['name'].widget.attrs['autocomplete'] = 'name'

    def clean_document(self):
        """Normalize the CPF or CNPJ before model-level validation."""
        return normalize_document(self.cleaned_data['document'])

    def clean(self):
        """Reject a document already registered in the current brokerage."""
        cleaned_data = super().clean()
        document = cleaned_data.get('document')
        brokerage_id = self.instance.brokerage_id
        if document and brokerage_id:
            existing = Client.objects.filter(
                brokerage_id=brokerage_id, document=document
            ).exclude(pk=self.instance.pk)
            if existing.exists():
                self.add_error(
                    'document',
                    'Já existe um cliente com este documento nesta corretora.',
                )
        return cleaned_data
