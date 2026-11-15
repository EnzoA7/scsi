"""Insurance policy records and visibility rules for brokerage users."""

import uuid
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from base.models import TenantModel, TenantQuerySet


class PolicyQuerySet(TenantQuerySet):
    """Scope policy records by brokerage and creator role."""

    def for_user(self, user):
        """Return all tenant policies to owners and own policies to staff."""
        queryset = super().for_user(user)
        if not getattr(user, 'is_authenticated', False):
            return queryset.none()
        if getattr(user, 'is_superuser', False) or getattr(user, 'role', None) == 'owner':
            return queryset
        if getattr(user, 'role', None) == 'agent':
            return queryset.filter(
                Q(created_by=user)
                | Q(agent__user=user)
                | Q(producer__agent__user=user)
            ).distinct()
        if getattr(user, 'role', None) == 'producer':
            return queryset.filter(Q(created_by=user) | Q(producer__user=user)).distinct()
        return queryset.none()


class PolicyManager(models.Manager.from_queryset(PolicyQuerySet)):
    """Expose policy visibility filtering through the model manager."""

    def for_user(self, user):
        """Delegate policy filtering to the custom queryset."""
        return self.get_queryset().for_user(user)


class Policy(TenantModel):
    """Issued insurance contract linked to its client, insurer, and branch."""

    class Status(models.TextChoices):
        """Lifecycle states available to an issued policy."""

        ACTIVE = 'active', _('Ativa')
        EXPIRED = 'expired', _('Vencida')
        CANCELED = 'canceled', _('Cancelada')

    number = models.CharField('número da apólice', max_length=24, blank=True)
    proposal = models.OneToOneField(
        'proposals.Proposal',
        on_delete=models.PROTECT,
        related_name='policy',
        verbose_name='proposta de origem',
        null=True,
        blank=True,
    )
    client = models.ForeignKey(
        'clients.Client',
        on_delete=models.PROTECT,
        related_name='policies',
        verbose_name='cliente',
    )
    insurance_company = models.ForeignKey(
        'insurers.InsuranceCompany',
        on_delete=models.PROTECT,
        related_name='policies',
        verbose_name='seguradora',
    )
    branch = models.ForeignKey(
        'insurers.Branch',
        on_delete=models.PROTECT,
        related_name='policies',
        verbose_name='ramo',
    )
    agent = models.ForeignKey(
        'partners.Agent',
        on_delete=models.PROTECT,
        related_name='policies',
        verbose_name='agente responsável',
        null=True,
        blank=True,
    )
    producer = models.ForeignKey(
        'partners.Producer',
        on_delete=models.PROTECT,
        related_name='policies',
        verbose_name='produtor responsável',
        null=True,
        blank=True,
    )
    premium = models.DecimalField(
        'prêmio',
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(0)],
    )
    commission_rate = models.DecimalField(
        'alíquota de comissão (%)',
        max_digits=5,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    commission_amount = models.DecimalField(
        'comissão da corretora', max_digits=14, decimal_places=2, default=0
    )
    start_date = models.DateField('início da vigência')
    end_date = models.DateField('fim da vigência')
    status = models.CharField(
        'situação', max_length=8, choices=Status.choices, default=Status.ACTIVE
    )
    ai_summary = models.TextField('resumo com IA', blank=True)
    created_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        related_name='created_policies',
        verbose_name='responsável',
    )

    objects = PolicyManager()

    class Meta:
        ordering = ('-start_date', '-pk')
        verbose_name = 'apólice'
        verbose_name_plural = 'apólices'
        constraints = [
            models.UniqueConstraint(
                fields=('brokerage', 'number'), name='uniq_policy_number_tenant'
            ),
            models.CheckConstraint(
                condition=Q(commission_rate__gte=0, commission_rate__lte=100),
                name='policy_commission_rate_between_0_100',
            ),
            models.CheckConstraint(
                condition=Q(end_date__gte=models.F('start_date')),
                name='policy_end_on_or_after_start',
            ),
        ]
        indexes = [
            models.Index(fields=('brokerage', 'status')),
            models.Index(fields=('brokerage', 'end_date')),
            models.Index(fields=('brokerage', 'insurance_company', 'branch')),
            models.Index(fields=('created_by', 'status')),
        ]

    def clean(self):
        """Enforce valid dates and consistent tenant and proposal data."""
        super().clean()
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError(
                {'end_date': _('O fim da vigência deve ser igual ou posterior ao início.')}
            )
        for field_name in (
            'proposal', 'client', 'insurance_company', 'branch', 'agent', 'producer'
        ):
            related = getattr(self, field_name, None)
            if (
                related is not None
                and self.brokerage_id is not None
                and related.brokerage_id != self.brokerage_id
            ):
                raise ValidationError(
                    {field_name: _('Selecione um cadastro da sua corretora.')}
                )
        if self.proposal_id:
            if self.agent_id is None and self.proposal.agent_id:
                self.agent = self.proposal.agent
            elif self.agent_id != self.proposal.agent_id:
                raise ValidationError({
                    'agent': _('O agente deve ser o mesmo da proposta de origem.')
                })
            if self.producer_id is None and self.proposal.producer_id:
                self.producer = self.proposal.producer
            elif self.producer_id != self.proposal.producer_id:
                raise ValidationError({
                    'producer': _('O produtor deve ser o mesmo da proposta de origem.')
                })
        if self.proposal_id and any((
            self.client_id != self.proposal.client_id,
            self.insurance_company_id != self.proposal.insurance_company_id,
            self.branch_id != self.proposal.branch_id,
        )):
            raise ValidationError(
                {'proposal': _('A apólice deve manter o cliente, a seguradora e o ramo da proposta de origem.')}
            )
        if self.producer_id:
            producer_agent_id = self.producer.agent_id
            if producer_agent_id and not self.agent_id:
                self.agent = self.producer.agent
            elif producer_agent_id != self.agent_id:
                raise ValidationError({
                    'producer': _('O produtor deve pertencer ao agente selecionado.')
                })
        if self.agent_id and self.producer_id:
            if self.agent.commission_percent + self.producer.commission_percent > 100:
                raise ValidationError({
                    'producer': _('A soma dos repasses não pode ultrapassar 100%.')
                })
        if (
            self.created_by_id
            and self.brokerage_id is not None
            and self.created_by.brokerage_id != self.brokerage_id
        ):
            raise ValidationError(
                {'created_by': _('O responsável deve pertencer à mesma corretora.')}
            )

    def save(self, *args, **kwargs):
        """Generate a policy number and calculate commission before saving."""
        if not self.number:
            self.number = f'AP-{uuid.uuid4().hex[:12].upper()}'
        if self.premium is not None and self.commission_rate is not None:
            self.commission_amount = (
                self.premium * self.commission_rate / 100
            ).quantize(Decimal('0.01'))
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        """Return the policy number for display."""
        return self.number
