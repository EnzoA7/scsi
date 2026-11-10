"""Renewal forms with tenant-scoped source and generated policy choices."""

from django import forms
from django.db.models import Q

from policies.models import Policy

from .models import Renewal


class RenewalForm(forms.ModelForm):
    """Validate renewal details and restrict policy references to the tenant."""

    class Meta:
        model = Renewal
        fields = (
            'policy', 'renewal_date', 'new_end_date', 'new_premium', 'status',
            'generated_policy', 'notes',
        )
        widgets = {
            'renewal_date': forms.DateInput(attrs={'type': 'date'}),
            'new_end_date': forms.DateInput(attrs={'type': 'date'}),
            'new_premium': forms.NumberInput(attrs={'min': '0', 'step': '0.01'}),
            'notes': forms.Textarea(attrs={'rows': 4}),
        }
        labels = {
            'policy': 'Apólice de origem',
            'renewal_date': 'Data da renovação',
            'new_end_date': 'Novo fim da vigência',
            'new_premium': 'Novo prêmio',
            'status': 'Situação',
            'generated_policy': 'Nova apólice gerada (opcional)',
        }

    def __init__(self, *args, user, **kwargs):
        """Restrict source and successor policies to those visible to the user."""
        super().__init__(*args, **kwargs)
        policies = Policy.objects.for_user(user).order_by('-start_date')
        self.fields['policy'].queryset = policies
        generated_policies = policies
        if self.instance.pk and self.instance.generated_policy_id:
            generated_policies = Policy.objects.filter(
                Q(pk__in=policies.values('pk'))
                | Q(
                    pk=self.instance.generated_policy_id,
                    brokerage_id=self.instance.brokerage_id,
                )
            )
        self.fields['generated_policy'].queryset = generated_policies
        self.fields['generated_policy'].required = False
        for field in self.fields.values():
            field.widget.attrs['class'] = (
                'form-select' if isinstance(field.widget, forms.Select) else 'form-control'
            )

    def clean(self):
        """Prevent linking the source policy as its own renewal result."""
        cleaned_data = super().clean()
        policy = cleaned_data.get('policy')
        generated_policy = cleaned_data.get('generated_policy')
        if policy and generated_policy and policy.pk == generated_policy.pk:
            self.add_error(
                'generated_policy',
                'A nova apólice deve ser diferente da apólice de origem.',
            )
        return cleaned_data
