"""Duralux-styled forms for pipeline configuration and deal management."""

from django import forms

from clients.models import Client
from insurers.models import Branch, InsuranceCompany
from partners.models import Agent, Producer

from .models import Deal, Pipeline, PipelineStage


class DuraluxModelForm(forms.ModelForm):
    """Apply the shared Duralux classes to CRM form controls."""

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


class PipelineForm(DuraluxModelForm):
    """Validate and style a brokerage pipeline name."""

    class Meta:
        model = Pipeline
        fields = ('name',)
        labels = {'name': 'Nome do pipeline'}
        widgets = {'name': forms.TextInput(attrs={'maxlength': 120})}


class PipelineStageForm(DuraluxModelForm):
    """Configure a stage's name, color, order, and terminal outcome."""

    class Meta:
        model = PipelineStage
        fields = ('name', 'color', 'order', 'is_won', 'is_lost')
        labels = {
            'name': 'Nome da etapa',
            'color': 'Cor',
            'order': 'Ordem',
            'is_won': 'Etapa de negócio ganho',
            'is_lost': 'Etapa de negócio perdido',
        }
        widgets = {
            'color': forms.TextInput(attrs={'type': 'color'}),
            'order': forms.NumberInput(attrs={'min': 0, 'step': 1}),
        }
        help_texts = {
            'order': 'Etapas com menor número aparecem primeiro.',
            'is_won': 'Identifica negócios ganhos no funil.',
            'is_lost': 'Identifica negócios perdidos no funil.',
        }

    def __init__(self, *args, pipeline, **kwargs):
        """Bind the stage to the selected pipeline instead of exposing it."""
        super().__init__(*args, **kwargs)
        self.pipeline = pipeline
        self.instance.pipeline = pipeline
        self.instance.brokerage_id = pipeline.brokerage_id

    def clean(self):
        """Prevent a stage from being marked both won and lost."""
        cleaned_data = super().clean()
        if cleaned_data.get('is_won') and cleaned_data.get('is_lost'):
            raise forms.ValidationError(
                'Uma etapa não pode ser ganha e perdida ao mesmo tempo.'
            )
        return cleaned_data


class DealForm(DuraluxModelForm):
    """Validate deal data and expose only records visible to its user."""

    class Meta:
        model = Deal
        fields = (
            'title',
            'client',
            'stage',
            'insurance_company',
            'branch',
            'agent',
            'producer',
            'value',
            'expected_close_date',
            'description',
        )
        labels = {
            'title': 'Nome da negociação',
            'client': 'Cliente',
            'stage': 'Etapa do pipeline',
            'insurance_company': 'Seguradora',
            'branch': 'Ramo',
            'agent': 'Agente responsável',
            'producer': 'Produtor responsável',
            'value': 'Valor estimado (prêmio)',
            'expected_close_date': 'Previsão de fechamento',
            'description': 'Descrição / observações',
        }
        widgets = {
            'value': forms.NumberInput(attrs={'min': '0', 'step': '0.01'}),
            'expected_close_date': forms.DateInput(attrs={'type': 'date'}),
            'description': forms.Textarea(attrs={'rows': 4}),
        }

    def __init__(self, *args, user, pipeline=None, **kwargs):
        """Restrict relation choices by brokerage and current pipeline."""
        super().__init__(*args, **kwargs)
        self.user = user
        self.pipeline = pipeline or (
            self.instance.stage.pipeline if self.instance.pk else None
        )
        self.fields['client'].required = False
        self.fields['insurance_company'].required = False
        self.fields['branch'].required = False
        self.fields['agent'].required = False
        self.fields['producer'].required = False
        self.fields['client'].queryset = Client.objects.for_user(user).order_by(
            'name'
        )
        self.fields['insurance_company'].queryset = (
            InsuranceCompany.objects.for_user(user).order_by('name')
        )
        self.fields['branch'].queryset = Branch.objects.for_user(user).order_by(
            'name'
        )
        self.fields['agent'].queryset = Agent.objects.for_user(user).filter(
            is_active=True
        ).order_by('name')
        self.fields['producer'].queryset = Producer.objects.for_user(user).filter(
            is_active=True
        ).order_by('name')
        stages = PipelineStage.objects.filter(brokerage_id=user.brokerage_id)
        if self.pipeline is not None:
            stages = stages.filter(pipeline=self.pipeline)
        self.fields['stage'].queryset = stages.order_by('order', 'pk')
