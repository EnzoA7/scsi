"""Brokerage commissions and their tenant-scoped partner payouts."""

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from base.models import TenantModel, TenantQuerySet


class CommissionQuerySet(TenantQuerySet):
    """Scope commission records by tenant and the user's payout relationships."""

    def for_user(self, user):
        """Return all brokerage commissions to owners and own payouts to partners."""
        queryset = super().for_user(user)
        if not getattr(user, 'is_authenticated', False):
            return queryset.none()
        if getattr(user, 'is_superuser', False) or getattr(user, 'role', None) == 'owner':
            return queryset
        return queryset.filter(
            splits__in=CommissionSplit.objects.for_user(user)
        ).distinct()


class CommissionManager(models.Manager.from_queryset(CommissionQuerySet)):
    """Expose role-aware commission visibility."""

    def for_user(self, user):
        """Return commission records visible to the supplied user."""
        return self.get_queryset().for_user(user)


class CommissionSplitQuerySet(TenantQuerySet):
    """Scope partner payout rows to each linked commercial account."""

    def for_user(self, user):
        """Return only the current agent's or producer's split rows."""
        queryset = super().for_user(user)
        if not getattr(user, 'is_authenticated', False):
            return queryset.none()
        if getattr(user, 'is_superuser', False) or getattr(user, 'role', None) == 'owner':
            return queryset
        if getattr(user, 'role', None) == 'agent':
            return queryset.filter(
                Q(agent__user=user) | Q(producer__agent__user=user)
            ).distinct()
        if getattr(user, 'role', None) == 'producer':
            return queryset.filter(producer__user=user)
        return queryset.none()


class CommissionSplitManager(
    models.Manager.from_queryset(CommissionSplitQuerySet)
):
    """Expose role-aware payout visibility."""

    def for_user(self, user):
        """Return split records visible to the supplied user."""
        return self.get_queryset().for_user(user)


class Commission(TenantModel):
    """Commission received by a brokerage for an issued insurance policy."""

    class Status(models.TextChoices):
        """Payment state for the commission due to the brokerage."""

        PENDING = 'pending', _('Pendente')
        PAID = 'paid', _('Paga')

    policy = models.OneToOneField(
        'policies.Policy',
        on_delete=models.PROTECT,
        related_name='commission_record',
        verbose_name='apólice',
    )
    base_amount = models.DecimalField(
        'prêmio base', max_digits=14, decimal_places=2
    )
    total_amount = models.DecimalField(
        'comissão da corretora', max_digits=14, decimal_places=2
    )
    status = models.CharField(
        'situação', max_length=8, choices=Status.choices, default=Status.PENDING
    )
    paid_at = models.DateTimeField('data de recebimento', null=True, blank=True)

    objects = CommissionManager()

    class Meta:
        ordering = ('-created_at', '-pk')
        verbose_name = 'comissão'
        verbose_name_plural = 'comissões'
        constraints = [
            models.CheckConstraint(
                condition=Q(base_amount__gte=0),
                name='commission_base_amount_nonnegative',
            ),
            models.CheckConstraint(
                condition=Q(total_amount__gte=0),
                name='commission_total_amount_nonnegative',
            ),
            models.CheckConstraint(
                condition=(
                    Q(status='pending', paid_at__isnull=True)
                    | Q(status='paid', paid_at__isnull=False)
                ),
                name='commission_paid_at_matches_status',
            ),
        ]
        indexes = [
            models.Index(fields=('brokerage', 'status')),
            models.Index(fields=('brokerage', 'created_at')),
        ]

    def clean(self):
        """Ensure the policy and its commission belong to the same tenant."""
        super().clean()
        if (
            self.policy_id
            and self.brokerage_id
            and self.policy.brokerage_id != self.brokerage_id
        ):
            raise ValidationError({
                'policy': _('A apólice deve pertencer à mesma corretora.')
            })
        if self.status == self.Status.PAID and self.paid_at is None:
            self.paid_at = timezone.now()
        elif self.status == self.Status.PENDING:
            self.paid_at = None

    def save(self, *args, **kwargs):
        """Validate status timestamps and tenant ownership before saving."""
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        """Return the related policy number for display."""
        return f'Comissão {self.policy.number}'


class CommissionSplit(TenantModel):
    """Configured payout share for one agent or producer on a commission."""

    class PartyType(models.TextChoices):
        """Commercial partner levels eligible to receive a split."""

        AGENT = 'agent', _('Agente')
        PRODUCER = 'producer', _('Produtor')

    class Status(models.TextChoices):
        """Payment state for a partner's payout."""

        PENDING = 'pending', _('Pendente')
        PAID = 'paid', _('Paga')

    commission = models.ForeignKey(
        Commission,
        on_delete=models.PROTECT,
        related_name='splits',
        verbose_name='comissão',
    )
    party_type = models.CharField(
        'nível', max_length=8, choices=PartyType.choices
    )
    agent = models.ForeignKey(
        'partners.Agent',
        on_delete=models.PROTECT,
        related_name='commission_splits',
        verbose_name='agente',
        null=True,
        blank=True,
    )
    producer = models.ForeignKey(
        'partners.Producer',
        on_delete=models.PROTECT,
        related_name='commission_splits',
        verbose_name='produtor',
        null=True,
        blank=True,
    )
    percent = models.DecimalField(
        'percentual (%)',
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    amount = models.DecimalField('valor do repasse', max_digits=14, decimal_places=2)
    status = models.CharField(
        'situação', max_length=8, choices=Status.choices, default=Status.PENDING
    )
    paid_at = models.DateTimeField('data de pagamento', null=True, blank=True)

    objects = CommissionSplitManager()

    class Meta:
        ordering = ('party_type', 'pk')
        verbose_name = 'repasse de comissão'
        verbose_name_plural = 'repasses de comissão'
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(party_type='agent', agent__isnull=False, producer__isnull=True)
                    | Q(party_type='producer', agent__isnull=True, producer__isnull=False)
                ),
                name='commission_split_party_matches_relation',
            ),
            models.CheckConstraint(
                condition=Q(percent__gte=0, percent__lte=100),
                name='commission_split_percent_between_0_100',
            ),
            models.CheckConstraint(
                condition=Q(amount__gte=0),
                name='commission_split_amount_nonnegative',
            ),
            models.CheckConstraint(
                condition=(
                    Q(status='pending', paid_at__isnull=True)
                    | Q(status='paid', paid_at__isnull=False)
                ),
                name='commission_split_paid_at_matches_status',
            ),
            models.UniqueConstraint(
                fields=('commission', 'agent'),
                condition=Q(party_type='agent'),
                name='uniq_commission_agent_split',
            ),
            models.UniqueConstraint(
                fields=('commission', 'producer'),
                condition=Q(party_type='producer'),
                name='uniq_commission_producer_split',
            ),
        ]
        indexes = [
            models.Index(fields=('brokerage', 'status')),
            models.Index(fields=('brokerage', 'party_type')),
        ]

    def clean(self):
        """Validate level, selected partner, assigned policy, and tenant."""
        super().clean()
        if self.commission_id and self.brokerage_id:
            commission = self.commission
            if commission.brokerage_id != self.brokerage_id:
                raise ValidationError({
                    'commission': _('A comissão deve pertencer à mesma corretora.')
                })
            if self.party_type == self.PartyType.AGENT:
                if self.agent_id is None or self.producer_id is not None:
                    raise ValidationError({
                        'agent': _('Selecione somente um agente para este repasse.')
                    })
                if self.agent.brokerage_id != self.brokerage_id:
                    raise ValidationError({
                        'agent': _('O agente deve pertencer à mesma corretora.')
                    })
                if commission.policy.agent_id != self.agent_id:
                    raise ValidationError({
                        'agent': _('O agente não está atribuído à apólice.')
                    })
            elif self.party_type == self.PartyType.PRODUCER:
                if self.producer_id is None or self.agent_id is not None:
                    raise ValidationError({
                        'producer': _('Selecione somente um produtor para este repasse.')
                    })
                if self.producer.brokerage_id != self.brokerage_id:
                    raise ValidationError({
                        'producer': _('O produtor deve pertencer à mesma corretora.')
                    })
                if commission.policy.producer_id != self.producer_id:
                    raise ValidationError({
                        'producer': _('O produtor não está atribuído à apólice.')
                    })
            else:
                raise ValidationError({'party_type': _('Selecione um nível válido.')})
        if self.status == self.Status.PAID and self.paid_at is None:
            self.paid_at = timezone.now()
        elif self.status == self.Status.PENDING:
            self.paid_at = None

    def save(self, *args, **kwargs):
        """Validate payout relationships and payment status before saving."""
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        """Return the recipient and associated commission for display."""
        recipient = self.agent if self.party_type == self.PartyType.AGENT else self.producer
        return f'Repasse para {recipient}'
