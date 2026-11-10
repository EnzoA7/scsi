"""Insurance claims with tenant, policy, and covered-item validation."""

import uuid

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from base.models import TenantModel, TenantQuerySet


class ClaimQuerySet(TenantQuerySet):
    """Restrict claims to the policies visible to each brokerage user."""

    def for_user(self, user):
        """Return tenant claims owned by the user or their visible policy set."""
        queryset = super().for_user(user)
        if not getattr(user, 'is_authenticated', False):
            return queryset.none()
        if getattr(user, 'is_superuser', False) or getattr(user, 'role', None) == 'owner':
            return queryset
        return queryset.filter(policy__created_by=user)


class ClaimManager(models.Manager.from_queryset(ClaimQuerySet)):
    """Expose claim visibility filtering through the model manager."""

    def for_user(self, user):
        """Delegate claim visibility filtering to the custom queryset."""
        return self.get_queryset().for_user(user)


class Claim(TenantModel):
    """Reported event concerning an item insured by a policy."""

    class Status(models.TextChoices):
        """Lifecycle states for a claim."""

        OPEN = 'open', _('Aberto')
        IN_ANALYSIS = 'in_analysis', _('Em análise')
        APPROVED = 'approved', _('Aprovado')
        PARTIAL = 'partial', _('Aprovado parcialmente')
        REJECTED = 'rejected', _('Recusado')
        PAID = 'paid', _('Pago')
        CLOSED = 'closed', _('Encerrado')

    number = models.CharField('número do sinistro', max_length=24, blank=True)
    policy = models.ForeignKey(
        'policies.Policy',
        on_delete=models.PROTECT,
        related_name='claims',
        verbose_name='apólice',
    )
    covered_item = models.ForeignKey(
        'coverages.CoveredItem',
        on_delete=models.PROTECT,
        related_name='claims',
        verbose_name='item coberto',
    )
    status = models.CharField(
        'situação', max_length=12, choices=Status.choices, default=Status.OPEN
    )
    occurrence_date = models.DateField('data da ocorrência')
    reported_at = models.DateTimeField('comunicado em', auto_now_add=True)
    description = models.TextField('descrição')
    estimated_amount = models.DecimalField(
        'valor estimado',
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(0)],
    )
    approved_amount = models.DecimalField(
        'valor aprovado',
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(0)],
        null=True,
        blank=True,
    )
    ai_summary = models.TextField('resumo com IA', blank=True)
    created_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        related_name='created_claims',
        verbose_name='responsável',
    )

    objects = ClaimManager()

    class Meta:
        ordering = ('-occurrence_date', '-pk')
        verbose_name = 'sinistro'
        verbose_name_plural = 'sinistros'
        constraints = [
            models.UniqueConstraint(
                fields=('brokerage', 'number'), name='uniq_claim_number_tenant'
            ),
            models.CheckConstraint(
                condition=Q(
                    status__in=(
                        'open', 'in_analysis', 'approved', 'partial',
                        'rejected', 'paid', 'closed',
                    )
                ),
                name='claim_status_valid',
            ),
            models.CheckConstraint(
                condition=Q(estimated_amount__gte=0), name='claim_estimated_amount_nonnegative'
            ),
            models.CheckConstraint(
                condition=Q(approved_amount__isnull=True) | Q(approved_amount__gte=0),
                name='claim_approved_amount_nonnegative',
            ),
        ]
        indexes = [
            models.Index(fields=('brokerage', 'status')),
            models.Index(fields=('brokerage', 'occurrence_date')),
            models.Index(fields=('policy', 'covered_item')),
            models.Index(fields=('created_by', 'status')),
        ]

    def clean(self):
        """Require the covered item and policy to form the same tenant-owned pair."""
        super().clean()
        if self.policy_id and self.covered_item_id:
            if self.covered_item.policy_id != self.policy_id:
                raise ValidationError({
                    'covered_item': _('Selecione um item coberto desta apólice.')
                })
        for field_name in ('policy', 'covered_item'):
            related = getattr(self, field_name, None)
            if (
                related is not None
                and self.brokerage_id is not None
                and related.brokerage_id != self.brokerage_id
            ):
                raise ValidationError({
                    field_name: _('Selecione um cadastro da sua corretora.')
                })
        if (
            self.created_by_id
            and self.brokerage_id is not None
            and self.created_by.brokerage_id != self.brokerage_id
        ):
            raise ValidationError({
                'created_by': _('O responsável deve pertencer à mesma corretora.')
            })

    def save(self, *args, **kwargs):
        """Generate a claim number and validate its policy-item relationship."""
        if not self.number:
            self.number = f'SIN-{uuid.uuid4().hex[:12].upper()}'
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        """Return the claim number for display."""
        return self.number
