"""Covered items and coverage models with tenant and parent-record checks."""

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from base.models import TenantModel, TenantQuerySet


class CoveredItemQuerySet(TenantQuerySet):
    """Scope covered items to the brokerage and creating user."""

    def for_user(self, user):
        """Return items attached to records visible to the user."""
        queryset = super().for_user(user)
        if not getattr(user, 'is_authenticated', False):
            return queryset.none()
        if getattr(user, 'is_superuser', False) or getattr(user, 'role', None) == 'owner':
            return queryset
        return queryset.filter(
            Q(proposal__created_by=user) | Q(policy__created_by=user)
        )


class CoveredItemManager(models.Manager.from_queryset(CoveredItemQuerySet)):
    """Expose covered-item visibility filtering on the model manager."""

    def for_user(self, user):
        """Delegate covered-item visibility filtering to its queryset."""
        return self.get_queryset().for_user(user)


class CoverageQuerySet(TenantQuerySet):
    """Scope coverage queries to visible parent items."""

    def for_user(self, user):
        """Return coverages attached to items visible to the current user."""
        queryset = super().for_user(user)
        if not getattr(user, 'is_authenticated', False):
            return queryset.none()
        if getattr(user, 'is_superuser', False) or getattr(user, 'role', None) == 'owner':
            return queryset
        return queryset.filter(
            Q(covered_item__proposal__created_by=user)
            | Q(covered_item__policy__created_by=user)
        )


class CoverageManager(models.Manager.from_queryset(CoverageQuerySet)):
    """Expose coverage visibility filtering on the model manager."""

    def for_user(self, user):
        """Delegate coverage visibility filtering to its queryset."""
        return self.get_queryset().for_user(user)


class CoveredItem(TenantModel):
    """Insured asset attached to exactly one proposal or policy."""

    class Type(models.TextChoices):
        """Supported categories of insured assets."""

        VEHICLE = 'vehicle', _('Veículo')
        REAL_ESTATE = 'real_estate', _('Imóvel')
        FLEET = 'fleet', _('Frota')
        TRAVEL = 'travel', _('Viagem')
        LIFE = 'life', _('Vida')
        OTHER = 'other', _('Outro')

    proposal = models.ForeignKey(
        'proposals.Proposal',
        on_delete=models.CASCADE,
        related_name='covered_items',
        verbose_name='proposta',
        null=True,
        blank=True,
    )
    policy = models.ForeignKey(
        'policies.Policy',
        on_delete=models.CASCADE,
        related_name='covered_items',
        verbose_name='apólice',
        null=True,
        blank=True,
    )
    item_type = models.CharField(
        'tipo do item', max_length=20, choices=Type.choices
    )
    title = models.CharField('título', max_length=200)
    description = models.TextField('descrição', blank=True)
    insured_value = models.DecimalField(
        'valor segurado',
        max_digits=14,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    attributes = models.JSONField('atributos adicionais', default=dict, blank=True)

    objects = CoveredItemManager()

    class Meta:
        ordering = ('title', 'pk')
        verbose_name = 'item coberto'
        verbose_name_plural = 'itens cobertos'
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(proposal__isnull=False, policy__isnull=True)
                    | Q(proposal__isnull=True, policy__isnull=False)
                ),
                name='covered_item_exactly_one_parent',
            ),
        ]
        indexes = [
            models.Index(fields=('brokerage', 'item_type')),
            models.Index(fields=('brokerage', 'title')),
        ]

    def clean(self):
        """Enforce a single parent record and matching brokerage ownership."""
        super().clean()
        proposal = self._state.fields_cache.get('proposal')
        policy = self._state.fields_cache.get('policy')
        has_proposal = self.proposal_id is not None or proposal is not None
        has_policy = self.policy_id is not None or policy is not None
        if has_proposal == has_policy:
            raise ValidationError(
                _('O item deve pertencer a uma proposta ou a uma apólice, nunca às duas.')
            )
        parent = proposal or policy
        if parent is None:
            parent = self.proposal or self.policy
        if (
            parent is not None
            and self.brokerage_id is not None
            and parent.brokerage_id != self.brokerage_id
        ):
            raise ValidationError(
                {'brokerage': _('O registro relacionado pertence a outra corretora.')}
            )

    def save(self, *args, **kwargs):
        """Validate the item's parent and tenant before persisting it."""
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        """Return the item's title for display."""
        return self.title


class Coverage(TenantModel):
    """Coverage limit and description associated with an insured item."""

    covered_item = models.ForeignKey(
        CoveredItem,
        on_delete=models.CASCADE,
        related_name='coverages',
        verbose_name='item coberto',
    )
    name = models.CharField('nome da cobertura', max_length=150)
    description = models.TextField('descrição', blank=True)
    insured_amount = models.DecimalField(
        'limite da cobertura',
        max_digits=14,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )

    objects = CoverageManager()

    class Meta:
        ordering = ('name', 'pk')
        verbose_name = 'cobertura'
        verbose_name_plural = 'coberturas'
        indexes = [models.Index(fields=('brokerage', 'covered_item'))]

    def clean(self):
        """Ensure the covered item belongs to the same brokerage."""
        super().clean()
        if (
            self.covered_item_id
            and self.brokerage_id is not None
            and self.covered_item.brokerage_id != self.brokerage_id
        ):
            raise ValidationError(
                {'brokerage': _('O item coberto pertence a outra corretora.')}
            )

    def save(self, *args, **kwargs):
        """Validate brokerage ownership before persisting the coverage."""
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        """Return the coverage name for display."""
        return self.name
