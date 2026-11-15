"""Forms and inline formsets for proposals, insured items, and coverages."""

import json

from django import forms
from django.db.models import Q
from django.forms import inlineformset_factory

from clients.models import Client
from crm.models import Deal
from coverages.models import Coverage, CoveredItem
from insurers.models import Branch, InsuranceCompany
from partners.models import Agent, Producer

from .models import Proposal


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


class ProposalForm(DuraluxModelForm):
    """Validate proposal values and expose tenant-visible related records."""

    class Meta:
        model = Proposal
        fields = (
            'client', 'deal', 'insurance_company', 'branch', 'agent', 'producer',
            'status', 'base_premium', 'commission_rate', 'start_date',
            'end_date', 'notes',
        )
        widgets = {
            'base_premium': forms.NumberInput(attrs={'min': '0', 'step': '0.01'}),
            'commission_rate': forms.NumberInput(
                attrs={'min': '0', 'max': '100', 'step': '0.01'}
            ),
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'end_date': forms.DateInput(attrs={'type': 'date'}),
            'notes': forms.Textarea(attrs={'rows': 3}),
        }
        labels = {
            'deal': 'Negociação de origem (opcional)',
            'base_premium': 'Prêmio',
            'commission_rate': 'Alíquota de comissão (%)',
            'start_date': 'Início pretendido da vigência',
            'end_date': 'Fim pretendido da vigência',
            'notes': 'Observações',
        }
        help_texts = {
            'start_date': 'Necessário para gerar a apólice.',
            'end_date': 'Necessário para gerar a apólice.',
            'commission_rate': 'Percentual da comissão recebida pela corretora.',
        }

    def __init__(self, *args, user, **kwargs):
        """Limit related choices and prevent editing converted status."""
        super().__init__(*args, **kwargs)
        self.fields['status'].choices = tuple(
            choice for choice in Proposal.Status.choices
            if choice[0] != Proposal.Status.CONVERTED
        )
        self.fields['client'].queryset = Client.objects.for_user(user).order_by('name')
        self.fields['deal'].required = False
        self.fields['deal'].queryset = Deal.objects.for_user(user).order_by(
            'title'
        )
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


class CoveredItemForm(DuraluxModelForm):
    """Validate covered-item details and format JSON attributes for editing."""

    class Meta:
        model = CoveredItem
        fields = ('item_type', 'title', 'description', 'insured_value', 'attributes')
        widgets = {
            'description': forms.Textarea(attrs={'rows': 2}),
            'insured_value': forms.NumberInput(attrs={'min': '0', 'step': '0.01'}),
            'attributes': forms.Textarea(
                attrs={'rows': 3, 'spellcheck': 'false', 'class': 'form-control font-monospace'}
            ),
        }
        labels = {
            'item_type': 'Tipo de item',
            'title': 'Identificação',
            'description': 'Descrição',
            'insured_value': 'Valor segurado',
            'attributes': 'Atributos adicionais (JSON)',
        }
        help_texts = {
            'attributes': 'Ex.: {"placa": "ABC1D23", "ano": 2024}. Use {} quando não houver atributos.',
        }

    def __init__(self, *args, **kwargs):
        """Render existing JSON attributes as readable form input."""
        super().__init__(*args, **kwargs)
        value = self.initial.get('attributes')
        if value is not None and not isinstance(value, str):
            self.initial['attributes'] = json.dumps(value, ensure_ascii=False, indent=2)

    def clean_attributes(self):
        """Require additional item attributes to be a JSON object."""
        attributes = self.cleaned_data.get('attributes')
        if attributes in (None, ''):
            return {}
        if not isinstance(attributes, dict):
            raise forms.ValidationError('Informe os atributos como um objeto JSON (chave e valor).')
        return attributes


class CoverageForm(DuraluxModelForm):
    """Validate the name, description, and insured limit of a coverage."""

    class Meta:
        model = Coverage
        fields = ('name', 'description', 'insured_amount')
        widgets = {
            'description': forms.Textarea(attrs={'rows': 2}),
            'insured_amount': forms.NumberInput(attrs={'min': '0', 'step': '0.01'}),
        }
        labels = {
            'name': 'Cobertura',
            'description': 'Descrição',
            'insured_amount': 'Limite da cobertura',
        }


CoveredItemFormSet = inlineformset_factory(
    Proposal,
    CoveredItem,
    form=CoveredItemForm,
    extra=1,
    can_delete=True,
    max_num=30,
    validate_max=True,
)

CoverageFormSet = inlineformset_factory(
    CoveredItem,
    Coverage,
    form=CoverageForm,
    extra=1,
    can_delete=True,
    max_num=30,
    validate_max=True,
)
