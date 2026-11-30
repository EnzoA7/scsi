"""Validated, tenant-aware filters shared by report screens and exports."""

from django import forms

from insurers.models import Branch, InsuranceCompany
from partners.models import Agent, Producer


REPORT_STATUS_CHOICES = {
    'clients': [('active', 'Com apólice ativa')],
    'production': [
        ('draft', 'Rascunho'),
        ('submitted', 'Enviada'),
        ('approved', 'Aprovada'),
        ('rejected', 'Recusada'),
        ('converted', 'Convertida'),
        ('canceled', 'Cancelada'),
        ('active', 'Apólice ativa'),
        ('expired', 'Apólice vencida'),
    ],
    'premiums': [
        ('active', 'Ativa'),
        ('expired', 'Vencida'),
        ('canceled', 'Cancelada'),
    ],
    'commissions': [('pending', 'Pendente'), ('paid', 'Paga')],
    'claims': [
        ('open', 'Aberto'),
        ('in_analysis', 'Em análise'),
        ('approved', 'Aprovado'),
        ('partial', 'Aprovado parcialmente'),
        ('rejected', 'Recusado'),
        ('paid', 'Pago'),
        ('closed', 'Encerrado'),
    ],
    'renewals': [
        ('pending', 'Pendente'),
        ('scheduled', 'Agendada'),
        ('done', 'Concluída'),
        ('canceled', 'Cancelada'),
        ('active', 'Apólice ativa'),
        ('expired', 'Apólice vencida'),
    ],
    'funnel': [
        ('open', 'Em andamento'),
        ('won', 'Ganho'),
        ('lost', 'Perdido'),
    ],
}
ALL_STATUS_CHOICES = []
_all_status_values = set()
for _choices in REPORT_STATUS_CHOICES.values():
    for _value, _label in _choices:
        if _value not in _all_status_values:
            ALL_STATUS_CHOICES.append((_value, _label))
            _all_status_values.add(_value)


class ReportFilterForm(forms.Form):
    """Validate common report filters and scope choice fields to the user."""

    date_from = forms.DateField(
        label='De',
        required=False,
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
    )
    date_to = forms.DateField(
        label='Até',
        required=False,
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
    )
    insurer = forms.ModelChoiceField(
        label='Seguradora',
        required=False,
        queryset=InsuranceCompany.objects.none(),
        empty_label='Todas',
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    branch = forms.ModelChoiceField(
        label='Ramo',
        required=False,
        queryset=Branch.objects.none(),
        empty_label='Todos',
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    agent = forms.ModelChoiceField(
        label='Agente',
        required=False,
        queryset=Agent.objects.none(),
        empty_label='Todos',
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    producer = forms.ModelChoiceField(
        label='Produtor',
        required=False,
        queryset=Producer.objects.none(),
        empty_label='Todos',
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    status = forms.ChoiceField(
        label='Situação',
        required=False,
        choices=(),
        widget=forms.Select(attrs={'class': 'form-select'}),
    )

    def __init__(self, *args, user, report=None, include_status=True, **kwargs):
        """Bind options to the brokerage and report type for this request."""
        super().__init__(*args, **kwargs)
        self.fields['insurer'].queryset = InsuranceCompany.objects.for_user(
            user
        ).order_by('name')
        self.fields['branch'].queryset = Branch.objects.for_user(user).order_by(
            'name'
        )
        self.fields['agent'].queryset = Agent.objects.for_user(user).order_by(
            'name'
        )
        self.fields['producer'].queryset = Producer.objects.for_user(
            user
        ).order_by('name')
        if include_status:
            choices = (
                ALL_STATUS_CHOICES
                if report == 'all'
                else REPORT_STATUS_CHOICES.get(report, ())
            )
            self.fields['status'].choices = [('', 'Todas')] + list(choices)
        else:
            self.fields.pop('status')

    def clean(self):
        """Reject inverted date ranges before they reach report queries."""
        cleaned_data = super().clean()
        date_from = cleaned_data.get('date_from')
        date_to = cleaned_data.get('date_to')
        if date_from and date_to and date_from > date_to:
            self.add_error('date_to', 'A data final deve ser igual ou posterior à inicial.')
        return cleaned_data
