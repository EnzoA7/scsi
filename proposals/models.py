"""Proposal records, tenant-aware visibility, and commission calculations."""

import uuid
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from base.models import TenantModel, TenantQuerySet


class ProposalQuerySet(TenantQuerySet):
    """Scope proposal records by brokerage and creator role."""

    def for_user(self, user):
        """Return all tenant proposals to owners and own proposals to staff."""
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
        return queryset.filter(created_by=user)


class ProposalManager(models.Manager.from_queryset(ProposalQuerySet)):
    """Expose proposal visibility filtering through the model manager."""

    def for_user(self, user):
        """Delegate proposal visibility filtering to its queryset."""
        return self.get_queryset().for_user(user)


class Proposal(TenantModel):
    """Offer from an insurer for a client, before conversion to a policy."""

    class Status(models.TextChoices):
        """Workflow states for a proposal before and after approval."""

        DRAFT = 'draft', _('Rascunho')
        SUBMITTED = 'submitted', _('Enviada')
        APPROVED = 'approved', _('Aprovada')
        REJECTED = 'rejected', _('Recusada')
        CONVERTED = 'converted', _('Convertida em apólice')
        CANCELED = 'canceled', _('Cancelada')

    number = models.CharField('número', max_length=24, blank=True)
    client = models.ForeignKey(
        'clients.Client',
        on_delete=models.PROTECT,
        related_name='proposals',
        verbose_name='cliente',
    )
    deal = models.ForeignKey(
        'crm.Deal',
        on_delete=models.PROTECT,
        related_name='proposals',
        verbose_name='negociação de origem',
        null=True,
        blank=True,
    )
    insurance_company = models.ForeignKey(
        'insurers.InsuranceCompany',
        on_delete=models.PROTECT,
        related_name='proposals',
        verbose_name='seguradora',
    )
    branch = models.ForeignKey(
        'insurers.Branch',
        on_delete=models.PROTECT,
        related_name='proposals',
        verbose_name='ramo',
    )
    agent = models.ForeignKey(
        'partners.Agent',
        on_delete=models.PROTECT,
        related_name='proposals',
        verbose_name='agente responsável',
        null=True,
        blank=True,
    )
    producer = models.ForeignKey(
        'partners.Producer',
        on_delete=models.PROTECT,
        related_name='proposals',
        verbose_name='produtor responsável',
        null=True,
        blank=True,
    )
    status = models.CharField(
        'situação', max_length=10, choices=Status.choices, default=Status.DRAFT
    )
    base_premium = models.DecimalField(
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
    start_date = models.DateField('início pretendido', null=True, blank=True)
    end_date = models.DateField('fim pretendido', null=True, blank=True)
    notes = models.TextField('observações', blank=True)
    ai_summary = models.TextField('resumo com IA', blank=True)
    created_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        related_name='created_proposals',
        verbose_name='responsável',
    )

    objects = ProposalManager()

    class Meta:
        ordering = ('-created_at', '-pk')
        verbose_name = 'proposta'
        verbose_name_plural = 'propostas'
        constraints = [
            models.UniqueConstraint(
                fields=('brokerage', 'number'), name='uniq_proposal_number_tenant'
            ),
            models.CheckConstraint(
                condition=Q(commission_rate__gte=0, commission_rate__lte=100),
                name='proposal_commission_rate_between_0_100',
            ),
        ]
        indexes = [
            models.Index(fields=('brokerage', 'status')),
            models.Index(fields=('brokerage', 'created_at')),
            models.Index(fields=('brokerage', 'insurance_company', 'branch')),
            models.Index(fields=('created_by', 'status')),
        ]

    def clean(self):
        """Enforce valid dates and brokerage ownership of related data."""
        super().clean()
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError(
                {'end_date': _('A data final deve ser igual ou posterior à inicial.')}
            )
        for field_name in (
            'client', 'deal', 'insurance_company', 'branch', 'agent',
            'producer'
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
        """Generate a proposal number and validate all model constraints."""
        if not self.number:
            self.number = f'PROP-{uuid.uuid4().hex[:12].upper()}'
        self.full_clean()
        return super().save(*args, **kwargs)

    @property
    def estimated_commission(self):
        """Return the estimated brokerage commission rounded to cents."""
        return (self.base_premium * self.commission_rate / 100).quantize(
            Decimal('0.01')
        )

    def __str__(self):
        """Return the proposal number for display."""
        return self.number
