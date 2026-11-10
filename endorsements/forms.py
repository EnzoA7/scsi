"""Endorsement forms with tenant-scoped policy choices."""

from django import forms

from policies.models import Policy

from .models import Endorsement


class EndorsementForm(forms.ModelForm):
    """Validate endorsement details against policies visible to the user."""

    class Meta:
        model = Endorsement
        fields = ('policy', 'kind', 'effective_date', 'description', 'premium_delta')
        widgets = {
            'effective_date': forms.DateInput(attrs={'type': 'date'}),
            'description': forms.Textarea(attrs={'rows': 4}),
            'premium_delta': forms.NumberInput(attrs={'step': '0.01'}),
        }
        labels = {
            'policy': 'Apólice',
            'kind': 'Tipo de endosso',
            'effective_date': 'Data de efetivação',
            'premium_delta': 'Ajuste de prêmio (positivo ou negativo)',
        }
        help_texts = {
            'kind': 'Informe o tipo de alteração contratual.',
            'premium_delta': 'Use um valor positivo para acréscimo e negativo para redução.',
        }

    def __init__(self, *args, user, **kwargs):
        """Restrict the policy selector to the current user's visible policies."""
        super().__init__(*args, **kwargs)
        self.fields['policy'].queryset = Policy.objects.for_user(user).order_by('-start_date')
        for field in self.fields.values():
            field.widget.attrs['class'] = (
                'form-select' if isinstance(field.widget, forms.Select) else 'form-control'
            )
