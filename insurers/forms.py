"""Forms for insurer and branch create and edit workflows."""

from django import forms

from accounts.validators import normalize_cnpj, validate_cnpj

from .models import Branch, InsuranceCompany


class DuraluxModelForm(forms.ModelForm):
    """Apply shared Duralux-compatible widget classes to model forms."""

    def __init__(self, *args, **kwargs):
        """Apply CSS classes according to each field's widget type."""
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, forms.Select):
                field.widget.attrs['class'] = 'form-select'
            elif isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs['class'] = 'form-check-input'
            else:
                field.widget.attrs['class'] = 'form-control'


class InsuranceCompanyForm(DuraluxModelForm):
    """Validate insurer details and enforce CNPJ uniqueness per brokerage."""

    cnpj = forms.CharField(
        label='CNPJ',
        max_length=18,
        help_text='Informe os 14 caracteres do CNPJ, com ou sem pontuação.',
        widget=forms.TextInput(attrs={'autocomplete': 'off', 'inputmode': 'text'}),
    )

    class Meta:
        model = InsuranceCompany
        fields = (
            'name',
            'cnpj',
            'contact_name',
            'email',
            'phone',
            'notes',
            'is_active',
        )
        widgets = {
            'notes': forms.Textarea(attrs={'rows': 4}),
        }
        labels = {
            'name': 'Razão social',
            'contact_name': 'Pessoa de contato',
            'email': 'Email de contato',
            'phone': 'Telefone de contato',
            'notes': 'Observações',
            'is_active': 'Seguradora ativa',
        }

    def clean_cnpj(self):
        """Normalize the CNPJ and reject brokerage-local duplicates."""
        cnpj = normalize_cnpj(self.cleaned_data['cnpj'])
        validate_cnpj(cnpj)
        brokerage_id = self.instance.brokerage_id
        if brokerage_id and InsuranceCompany.objects.filter(
            brokerage_id=brokerage_id, cnpj=cnpj
        ).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError(
                'Já existe uma seguradora com este CNPJ nesta corretora.'
            )
        return cnpj


class BranchForm(DuraluxModelForm):
    """Validate branch details and enforce tenant-local name uniqueness."""

    class Meta:
        model = Branch
        fields = ('name', 'description', 'is_active')
        widgets = {'description': forms.Textarea(attrs={'rows': 4})}
        labels = {
            'name': 'Nome do ramo',
            'description': 'Descrição',
            'is_active': 'Ramo ativo',
        }

    def clean_name(self):
        """Trim the branch name and reject tenant-local duplicates."""
        name = self.cleaned_data['name'].strip()
        brokerage_id = self.instance.brokerage_id
        if brokerage_id and Branch.objects.filter(
            brokerage_id=brokerage_id, name__iexact=name
        ).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError(
                'Já existe um ramo com este nome nesta corretora.'
            )
        return name
