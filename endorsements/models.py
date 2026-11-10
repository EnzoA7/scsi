"""Policy endorsement records with tenant-aware visibility."""

import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from base.models import TenantModel, TenantQuerySet


class EndorsementQuerySet(TenantQuerySet):
    """Restrict endorsements to policies visible to the brokerage user."""

    def for_user(self, user):
        """Return tenant endorsements for all or the user's visible policies."""
        queryset = super().for_user(user)
        if not getattr(user, 'is_authenticated', False):
            return queryset.none()
        if getattr(user, 'is_superuser', False) or getattr(user, 'role', None) == 'owner':
            return queryset
        return queryset.filter(policy__created_by=user)


class EndorsementManager(models.Manager.from_queryset(EndorsementQuerySet)):
    """Expose endorsement visibility filtering through the model manager."""

    def for_user(self, user):
        """Delegate endorsement visibility filtering to its queryset."""
        return self.get_queryset().for_user(user)


class Endorsement(TenantModel):
    """Contract change recorded against an issued insurance policy."""

    number = models.CharField('número do endosso', max_length=24, blank=True)
    policy = models.ForeignKey(
        'policies.Policy',
        on_delete=models.PROTECT,
        related_name='endorsements',
        verbose_name='apólice',
    )
    kind = models.CharField('tipo', max_length=100)
    effective_date = models.DateField('data de efetivação')
    description = models.TextField('descrição')
    premium_delta = models.DecimalField(
        'ajuste de prêmio', max_digits=14, decimal_places=2, default=0
    )
    created_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        related_name='created_endorsements',
        verbose_name='responsável',
    )

    objects = EndorsementManager()

    class Meta:
        ordering = ('-effective_date', '-pk')
        verbose_name = 'endosso'
        verbose_name_plural = 'endossos'
        constraints = [
            models.UniqueConstraint(
                fields=('brokerage', 'number'), name='uniq_endorsement_number_tenant'
            ),
        ]
        indexes = [
            models.Index(fields=('brokerage', 'effective_date')),
            models.Index(fields=('brokerage', 'policy')),
            models.Index(fields=('created_by', 'effective_date')),
        ]

    def clean(self):
        """Ensure the policy and creator belong to this endorsement's brokerage."""
        super().clean()
        if (
            self.policy_id
            and self.brokerage_id is not None
            and self.policy.brokerage_id != self.brokerage_id
        ):
            raise ValidationError({'policy': _('Selecione uma apólice da sua corretora.')})
        if (
            self.created_by_id
            and self.brokerage_id is not None
            and self.created_by.brokerage_id != self.brokerage_id
        ):
            raise ValidationError({
                'created_by': _('O responsável deve pertencer à mesma corretora.')
            })

    def save(self, *args, **kwargs):
        """Generate an endorsement number and validate tenant ownership."""
        if not self.number:
            self.number = f'END-{uuid.uuid4().hex[:12].upper()}'
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        """Return the endorsement number for display."""
        return self.number
