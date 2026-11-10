"""Claim forms with tenant-safe policy and covered-item choices."""

from django import forms

from coverages.models import CoveredItem
from policies.models import Policy

from .models import Claim


class CoveredItemChoiceField(forms.ModelChoiceField):
    """Identify each covered item by both its title and policy number."""

    def label_from_instance(self, obj):
        """Return a label that distinguishes similar items on different policies."""
        return f'{obj.title} — {obj.policy.number}'


class ClaimForm(forms.ModelForm):
    """Validate claim details and restrict related records to visible policies."""

    covered_item = CoveredItemChoiceField(
        queryset=CoveredItem.objects.none(), label='Item coberto'
    )

    class Meta:
        model = Claim
        fields = (
            'policy', 'covered_item', 'status', 'occurrence_date', 'description',
            'estimated_amount', 'approved_amount',
        )
        widgets = {
            'occurrence_date': forms.DateInput(attrs={'type': 'date'}),
            'description': forms.Textarea(attrs={'rows': 4}),
            'estimated_amount': forms.NumberInput(attrs={'min': '0', 'step': '0.01'}),
            'approved_amount': forms.NumberInput(attrs={'min': '0', 'step': '0.01'}),
        }
        labels = {
            'policy': 'Apólice',
            'status': 'Situação',
            'occurrence_date': 'Data da ocorrência',
            'estimated_amount': 'Valor estimado',
            'approved_amount': 'Valor aprovado (opcional)',
        }

    def __init__(self, *args, user, **kwargs):
        """Limit selectable policies and items to records visible to the user."""
        super().__init__(*args, **kwargs)
        policies = Policy.objects.for_user(user).select_related('client').order_by('-start_date')
        self.fields['policy'].queryset = policies
        self.fields['covered_item'].queryset = (
            CoveredItem.objects.for_user(user)
            .filter(policy__in=policies)
            .select_related('policy')
            .order_by('policy__number', 'title')
        )
        self.fields['approved_amount'].required = False
        for field in self.fields.values():
            field.widget.attrs['class'] = (
                'form-select' if isinstance(field.widget, forms.Select) else 'form-control'
            )

    def clean(self):
        """Reject an item that is not insured by the selected policy."""
        cleaned_data = super().clean()
        policy = cleaned_data.get('policy')
        covered_item = cleaned_data.get('covered_item')
        if policy and covered_item and covered_item.policy_id != policy.pk:
            self.add_error('covered_item', 'Selecione um item coberto desta apólice.')
        return cleaned_data
