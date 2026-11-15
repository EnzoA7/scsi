"""Tenant-scoped brokerage agents and their producers."""

import re
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from base.models import TenantModel, TenantQuerySet


def normalize_document(value):
    """Normalize an optional Brazilian identity document for consistent search."""
    return re.sub(r'[^0-9A-Za-z]', '', value or '').upper()


class PartnerQuerySet(TenantQuerySet):
    """Limit partner records to the tenant and team assigned to a user."""

    def for_user(self, user):
        """Return partner records visible to the user's commercial role."""
        queryset = super().for_user(user)
        if not getattr(user, 'is_authenticated', False):
            return queryset.none()
        if getattr(user, 'is_superuser', False) or getattr(user, 'role', None) == 'owner':
            return queryset
        if getattr(user, 'role', None) == 'agent':
            if self.model.__name__ == 'Agent':
                return queryset.filter(user=user)
            return queryset.filter(agent__user=user)
        if getattr(user, 'role', None) == 'producer':
            if self.model.__name__ == 'Agent':
                return queryset.filter(producers__user=user)
            return queryset.filter(user=user)
        return queryset.none()


class PartnerManager(models.Manager.from_queryset(PartnerQuerySet)):
    """Expose explicit role-aware partner filtering."""

    def for_user(self, user):
        """Return records visible to the supplied user."""
        return self.get_queryset().for_user(user)


class Agent(TenantModel):
    """Person or company partner that sells insurance for a brokerage."""

    name = models.CharField('nome', max_length=200)
    is_company = models.BooleanField('é empresa', default=False)
    document = models.CharField('CPF/CNPJ', max_length=20, blank=True)
    email = models.EmailField('email', blank=True)
    phone = models.CharField('telefone', max_length=30, blank=True)
    commission_percent = models.DecimalField(
        'percentual de repasse (%)',
        max_digits=5,
        decimal_places=2,
        default=Decimal('0'),
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    user = models.OneToOneField(
        'accounts.User',
        on_delete=models.SET_NULL,
        related_name='partner_agent',
        verbose_name='usuário vinculado',
        null=True,
        blank=True,
    )
    is_active = models.BooleanField('ativo', default=True)

    objects = PartnerManager()

    class Meta:
        ordering = ('name',)
        verbose_name = 'agente'
        verbose_name_plural = 'agentes'
        constraints = [
            models.UniqueConstraint(
                fields=('brokerage', 'document'),
                condition=~Q(document=''),
                name='uniq_agent_document_tenant',
            ),
            models.CheckConstraint(
                condition=Q(commission_percent__gte=0, commission_percent__lte=100),
                name='agent_commission_percent_between_0_100',
            ),
        ]
        indexes = [
            models.Index(fields=('brokerage', 'is_active')),
            models.Index(fields=('brokerage', 'name')),
        ]

    def clean(self):
        """Validate the linked account and brokerage-local partner data."""
        super().clean()
        self.document = normalize_document(self.document)
        if self.user_id:
            if self.user.brokerage_id != self.brokerage_id:
                raise ValidationError({
                    'user': _('O usuário deve pertencer à mesma corretora.')
                })
            if self.user.role != 'agent':
                raise ValidationError({
                    'user': _('Vincule somente um usuário com papel de agente.')
                })

    def save(self, *args, **kwargs):
        """Normalize the document and validate before persisting the agent."""
        self.document = normalize_document(self.document)
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        """Return the agent's name for relationship labels."""
        return self.name


class Producer(TenantModel):
    """Insurance producer working for an agent or directly for a brokerage."""

    agent = models.ForeignKey(
        Agent,
        on_delete=models.PROTECT,
        related_name='producers',
        verbose_name='agente responsável',
        null=True,
        blank=True,
    )
    name = models.CharField('nome', max_length=200)
    document = models.CharField('CPF/CNPJ', max_length=20, blank=True)
    email = models.EmailField('email', blank=True)
    phone = models.CharField('telefone', max_length=30, blank=True)
    commission_percent = models.DecimalField(
        'percentual de repasse (%)',
        max_digits=5,
        decimal_places=2,
        default=Decimal('0'),
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    user = models.OneToOneField(
        'accounts.User',
        on_delete=models.SET_NULL,
        related_name='partner_producer',
        verbose_name='usuário vinculado',
        null=True,
        blank=True,
    )
    is_active = models.BooleanField('ativo', default=True)

    objects = PartnerManager()

    class Meta:
        ordering = ('name',)
        verbose_name = 'produtor'
        verbose_name_plural = 'produtores'
        constraints = [
            models.UniqueConstraint(
                fields=('brokerage', 'document'),
                condition=~Q(document=''),
                name='uniq_producer_document_tenant',
            ),
            models.CheckConstraint(
                condition=Q(commission_percent__gte=0, commission_percent__lte=100),
                name='producer_commission_percent_between_0_100',
            ),
        ]
        indexes = [
            models.Index(fields=('brokerage', 'is_active')),
            models.Index(fields=('brokerage', 'agent')),
            models.Index(fields=('brokerage', 'name')),
        ]

    def clean(self):
        """Validate tenant ownership, role, and agent/producer percentages."""
        super().clean()
        self.document = normalize_document(self.document)
        if self.agent_id and self.agent.brokerage_id != self.brokerage_id:
            raise ValidationError({
                'agent': _('Selecione um agente da sua corretora.')
            })
        if self.user_id:
            if self.user.brokerage_id != self.brokerage_id:
                raise ValidationError({
                    'user': _('O usuário deve pertencer à mesma corretora.')
                })
            if self.user.role != 'producer':
                raise ValidationError({
                    'user': _('Vincule somente um usuário com papel de produtor.')
                })

    def save(self, *args, **kwargs):
        """Normalize the document and validate before persisting the producer."""
        self.document = normalize_document(self.document)
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        """Return the producer's name for relationship labels."""
        return self.name
