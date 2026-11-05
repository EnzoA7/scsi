"""Tenant-scoped insurance company and insurance branch models."""

from django.db import models
from accounts.validators import normalize_cnpj, validate_cnpj
from base.models import TenantModel


class InsuranceCompany(TenantModel):
    """Insurance provider and its brokerage-specific contact information."""

    name = models.CharField('razão social', max_length=200)
    cnpj = models.CharField(
        'CNPJ', max_length=14, validators=[validate_cnpj]
    )
    contact_name = models.CharField('pessoa de contato', max_length=150, blank=True)
    email = models.EmailField('email de contato', blank=True)
    phone = models.CharField('telefone de contato', max_length=30, blank=True)
    notes = models.TextField('observações', blank=True)
    is_active = models.BooleanField('ativa', default=True)

    class Meta:
        ordering = ('name',)
        verbose_name = 'seguradora'
        verbose_name_plural = 'seguradoras'
        constraints = [
            models.UniqueConstraint(
                fields=('brokerage', 'cnpj'),
                name='uniq_insurer_cnpj_tenant',
            ),
        ]
        indexes = [
            models.Index(fields=('brokerage', 'name')),
            models.Index(fields=('brokerage', 'is_active')),
        ]

    def save(self, *args, **kwargs):
        """Persist the insurer with a normalized, valid CNPJ."""
        self.cnpj = normalize_cnpj(self.cnpj)
        validate_cnpj(self.cnpj)
        return super().save(*args, **kwargs)

    def __str__(self):
        """Return the insurer's legal name for display."""
        return self.name


class Branch(TenantModel):
    """Insurance product branch configured by a brokerage."""

    name = models.CharField('nome do ramo', max_length=100)
    description = models.TextField('descrição', blank=True)
    is_active = models.BooleanField('ativo', default=True)

    class Meta:
        ordering = ('name',)
        verbose_name = 'ramo'
        verbose_name_plural = 'ramos'
        constraints = [
            models.UniqueConstraint(
                fields=('brokerage', 'name'),
                name='uniq_branch_name_tenant',
            ),
        ]
        indexes = [
            models.Index(fields=('brokerage', 'is_active')),
        ]

    def __str__(self):
        """Return the branch name for display."""
        return self.name
