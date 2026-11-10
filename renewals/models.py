"""Policy renewal records and upcoming-policy search helpers."""

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from base.models import TenantModel, TenantQuerySet


class RenewalQuerySet(TenantQuerySet):
    """Restrict renewals to policies visible to the brokerage user."""

    def for_user(self, user):
        """Return tenant renewals for all or the user's visible policies."""
        queryset = super().for_user(user)
        if not getattr(user, 'is_authenticated', False):
            return queryset.none()
        if getattr(user, 'is_superuser', False) or getattr(user, 'role', None) == 'owner':
            return queryset
        return queryset.filter(policy__created_by=user)


class RenewalManager(models.Manager.from_queryset(RenewalQuerySet)):
    """Expose renewal visibility filtering through the model manager."""

    def for_user(self, user):
        """Delegate renewal visibility filtering to its queryset."""
        return self.get_queryset().for_user(user)


class Renewal(TenantModel):
    """Renewal plan for an existing policy, optionally linked to its successor."""

    class Status(models.TextChoices):
        """Lifecycle states for a planned policy renewal."""

        PENDING = 'pending', _('Pendente')
        SCHEDULED = 'scheduled', _('Agendada')
        DONE = 'done', _('Concluída')
        CANCELED = 'canceled', _('Cancelada')

    policy = models.ForeignKey(
        'policies.Policy',
        on_delete=models.PROTECT,
        related_name='renewals',
        verbose_name='apólice de origem',
    )
    renewal_date = models.DateField('data da renovação')
    new_end_date = models.DateField('novo fim da vigência')
    new_premium = models.DecimalField(
        'novo prêmio',
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(0)],
    )
    status = models.CharField(
        'situação', max_length=10, choices=Status.choices, default=Status.PENDING
    )
    notes = models.TextField('observações', blank=True)
    generated_policy = models.OneToOneField(
        'policies.Policy',
        on_delete=models.SET_NULL,
        related_name='generated_by_renewal',
        verbose_name='nova apólice gerada',
        null=True,
        blank=True,
    )
    created_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        related_name='created_renewals',
        verbose_name='responsável',
    )

    objects = RenewalManager()

    class Meta:
        ordering = ('renewal_date', '-pk')
        verbose_name = 'renovação'
        verbose_name_plural = 'renovações'
        constraints = [
            models.CheckConstraint(
                condition=Q(
                    status__in=('pending', 'scheduled', 'done', 'canceled')
                ),
                name='renewal_status_valid',
            ),
            models.CheckConstraint(
                condition=Q(new_premium__gte=0), name='renewal_new_premium_nonnegative'
            ),
        ]
        indexes = [
            models.Index(fields=('brokerage', 'status')),
            models.Index(fields=('brokerage', 'renewal_date')),
            models.Index(fields=('brokerage', 'policy')),
            models.Index(fields=('created_by', 'status')),
        ]

    def clean(self):
        """Ensure the source, generated policy, and creator share a brokerage."""
        super().clean()
        if (
            self.generated_policy_id
            and self.policy_id
            and self.generated_policy_id == self.policy_id
        ):
            raise ValidationError({
                'generated_policy': _('A nova apólice deve ser diferente da apólice de origem.')
            })
        for field_name in ('policy', 'generated_policy'):
            related = getattr(self, field_name, None)
            if (
                related is not None
                and self.brokerage_id is not None
                and related.brokerage_id != self.brokerage_id
            ):
                raise ValidationError({
                    field_name: _('Selecione uma apólice da sua corretora.')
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
        """Validate the renewal and preserve its source-policy relationship."""
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        """Return the source policy and planned renewal date for display."""
        return f'{self.policy.number} · {self.renewal_date:%d/%m/%Y}'
