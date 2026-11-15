"""Forms for brokerage partner management."""

from django import forms
from django.db.models import Q

from accounts.models import User

from .models import Agent, Producer, normalize_document


class DuraluxModelForm(forms.ModelForm):
    """Apply the shared Duralux widget classes to partner forms."""

    def __init__(self, *args, **kwargs):
        """Set consistent classes for selects, checkboxes, and text inputs."""
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, forms.Select):
                field.widget.attrs['class'] = 'form-select'
            elif isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs['class'] = 'form-check-input'
            else:
                field.widget.attrs['class'] = 'form-control'


class AgentForm(DuraluxModelForm):
    """Validate an agent and offer only eligible tenant users to link."""

    class Meta:
        model = Agent
        fields = (
            'name', 'is_company', 'document', 'email', 'phone',
            'commission_percent', 'user', 'is_active',
        )
        widgets = {
            'commission_percent': forms.NumberInput(
                attrs={'min': '0', 'max': '100', 'step': '0.01'}
            ),
        }
        labels = {
            'name': 'Nome do agente',
            'is_company': 'Pessoa jurídica',
            'document': 'CPF/CNPJ',
            'commission_percent': 'Percentual de repasse (%)',
            'user': 'Usuário vinculado (opcional)',
            'is_active': 'Agente ativo',
        }
        help_texts = {
            'commission_percent': 'Percentual da comissão da corretora repassado ao agente.',
            'user': 'Vincule um usuário da corretora com papel de agente.',
        }

    def __init__(self, *args, user, **kwargs):
        """Restrict the account link to unassigned users with the agent role."""
        super().__init__(*args, **kwargs)
        self.request_user = user
        self.fields['user'].required = False
        eligible_users = User.objects.filter(
            brokerage_id=user.brokerage_id, role=User.Role.AGENT, is_active=True
        ).filter(Q(partner_agent__isnull=True) | Q(pk=self.instance.user_id))
        self.fields['user'].queryset = eligible_users.order_by('full_name', 'email')

    def clean_document(self):
        """Normalize the optional document before tenant-local uniqueness checks."""
        return normalize_document(self.cleaned_data.get('document'))


class ProducerForm(DuraluxModelForm):
    """Validate a producer and restrict agent/user choices to the tenant."""

    class Meta:
        model = Producer
        fields = (
            'agent', 'name', 'document', 'email', 'phone',
            'commission_percent', 'user', 'is_active',
        )
        widgets = {
            'commission_percent': forms.NumberInput(
                attrs={'min': '0', 'max': '100', 'step': '0.01'}
            ),
        }
        labels = {
            'agent': 'Agente responsável (opcional)',
            'name': 'Nome do produtor',
            'document': 'CPF/CNPJ',
            'commission_percent': 'Percentual de repasse (%)',
            'user': 'Usuário vinculado (opcional)',
            'is_active': 'Produtor ativo',
        }
        help_texts = {
            'agent': 'Deixe em branco se o produtor trabalhar diretamente para a corretora.',
            'commission_percent': 'Percentual da comissão da corretora repassado ao produtor.',
            'user': 'Vincule um usuário da corretora com papel de produtor.',
        }

    def __init__(self, *args, user, **kwargs):
        """Offer only active agents and unassigned producer-role accounts."""
        super().__init__(*args, **kwargs)
        self.fields['agent'].required = False
        self.fields['user'].required = False
        agent_queryset = Agent.objects.for_user(user).filter(is_active=True)
        if self.instance.agent_id:
            agent_queryset = Agent.objects.for_user(user).filter(
                Q(is_active=True) | Q(pk=self.instance.agent_id)
            )
        self.fields['agent'].queryset = agent_queryset.order_by('name')
        eligible_users = User.objects.filter(
            brokerage_id=user.brokerage_id, role=User.Role.PRODUCER, is_active=True
        ).filter(Q(partner_producer__isnull=True) | Q(pk=self.instance.user_id))
        self.fields['user'].queryset = eligible_users.order_by('full_name', 'email')

    def clean_document(self):
        """Normalize the optional document before tenant-local uniqueness checks."""
        return normalize_document(self.cleaned_data.get('document'))
