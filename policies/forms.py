"""Policy form validation and tenant-scoped related-object choices."""

from django import forms
from django.db.models import Q

from clients.models import Client
from insurers.models import Branch, InsuranceCompany
from partners.models import Agent, Producer
from proposals.models import Proposal

from .models import Policy


class PolicyForm(forms.ModelForm):
    """Validate policy details and tenant-scope related choices."""

    class Meta:
        model = Policy
        fields = (
            'proposal', 'client', 'insurance_company', 'branch', 'agent',
            'producer', 'premium', 'commission_rate', 'start_date',
            'end_date', 'status',
        )
        widgets = {
            'premium': forms.NumberInput(attrs={'min': '0', 'step': '0.01'}),
            'commission_rate': forms.NumberInput(
                attrs={'min': '0', 'max': '100', 'step': '0.01'}
            ),
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'end_date': forms.DateInput(attrs={'type': 'date'}),
        }
        labels = {
            'proposal': 'Proposta de origem (opcional)',
            'premium': 'Prêmio',
            'commission_rate': 'Alíquota de comissão (%)',
        }
        help_texts = {
            'commission_rate': 'A comissão da corretora é calculada automaticamente.',
        }

    def __init__(self, *args, user, **kwargs):
        """Restrict selectable proposals, clients, insurers, and branches."""
        super().__init__(*args, **kwargs)
        self.fields['proposal'].required = False
        proposal_queryset = Proposal.objects.for_user(user).filter(
            Q(status=Proposal.Status.APPROVED, policy__isnull=True)
            | Q(pk=self.instance.proposal_id)
        )
        self.fields['proposal'].queryset = proposal_queryset.order_by('-created_at')
        if self.instance.pk and self.instance.proposal_id:
            self.fields['proposal'].disabled = True
        self.fields['client'].queryset = Client.objects.for_user(user).order_by('name')
        self.fields['insurance_company'].queryset = (
            InsuranceCompany.objects.for_user(user).order_by('name')
        )
        self.fields['branch'].queryset = Branch.objects.for_user(user).order_by('name')
        agent_queryset = Agent.objects.for_user(user).filter(is_active=True)
        producer_queryset = Producer.objects.for_user(user).filter(is_active=True)
        if self.instance.agent_id:
            agent_queryset = Agent.objects.for_user(user).filter(
                Q(is_active=True) | Q(pk=self.instance.agent_id)
            )
        if self.instance.producer_id:
            producer_queryset = Producer.objects.for_user(user).filter(
                Q(is_active=True) | Q(pk=self.instance.producer_id)
            )
        self.fields['agent'].required = False
        self.fields['producer'].required = False
        self.fields['agent'].queryset = agent_queryset.order_by('name')
        self.fields['producer'].queryset = producer_queryset.order_by('name')
        for field in self.fields.values():
            field.widget.attrs['class'] = (
                'form-select' if isinstance(field.widget, forms.Select) else 'form-control'
            )
