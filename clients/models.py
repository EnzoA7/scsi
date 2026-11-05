"""Client models with tenant-aware access and Brazilian document checks."""

import re

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from accounts.validators import INVALID_CNPJ_MESSAGE, validate_cnpj
from base.models import TenantModel, TenantQuerySet


def normalize_document(value):
    """Remove document punctuation and normalize letters to uppercase."""
    return re.sub(r'[.\-/\s]', '', (value or '').strip()).upper()


def validate_cpf(value):
    """Validate CPF formatting and both modulo-11 check digits."""
    cpf = normalize_document(value)
    if len(cpf) != 11 or not cpf.isdigit() or len(set(cpf)) == 1:
        raise ValidationError(_('Informe um CPF válido.'), code='invalid_cpf')

    digits = [int(character) for character in cpf]
    first = sum(digit * weight for digit, weight in zip(digits[:9], range(10, 1, -1)))
    first = 0 if first % 11 < 2 else 11 - first % 11
    second = sum(
        digit * weight
        for digit, weight in zip(digits[:10], range(11, 1, -1))
    )
    second = 0 if second % 11 < 2 else 11 - second % 11
    if digits[-2:] != [first, second]:
        raise ValidationError(_('Informe um CPF válido.'), code='invalid_cpf')


class ClientQuerySet(TenantQuerySet):
    """Provide client queries scoped by brokerage and record ownership."""

    def for_user(self, user):
        """Return tenant clients to owners and created clients to staff."""
        queryset = super().for_user(user)
        if not getattr(user, 'is_authenticated', False):
            return queryset.none()
        if getattr(user, 'is_superuser', False) or getattr(
            user, 'role', None
        ) == 'owner':
            return queryset
        return queryset.filter(created_by=user)


class ClientManager(models.Manager.from_queryset(ClientQuerySet)):
    """Expose client-specific visibility filtering through the manager."""

    def for_user(self, user):
        """Delegate visibility filtering to the client queryset."""
        return self.get_queryset().for_user(user)


class Client(TenantModel):
    """Person or organization insured through a brokerage."""

    class Type(models.TextChoices):
        """Supported person and organization client categories."""

        INDIVIDUAL = 'individual', _('Pessoa física')
        COMPANY = 'company', _('Pessoa jurídica')

    client_type = models.CharField(
        'tipo de cliente', max_length=10, choices=Type.choices
    )
    name = models.CharField('nome / razão social', max_length=200)
    document = models.CharField('CPF / CNPJ', max_length=18, blank=True)
    email = models.EmailField('email', blank=True)
    phone = models.CharField('telefone', max_length=30, blank=True)
    birthdate = models.DateField('data de nascimento', null=True, blank=True)
    address = models.TextField('endereço', blank=True)
    notes = models.TextField('observações', blank=True)
    ai_summary = models.TextField('resumo com IA', blank=True)
    created_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        related_name='created_clients',
        verbose_name='cadastrado por',
        null=True,
        blank=True,
    )

    objects = ClientManager()

    class Meta:
        ordering = ('name',)
        verbose_name = 'cliente'
        verbose_name_plural = 'clientes'
        constraints = [
            models.UniqueConstraint(
                fields=('brokerage', 'document'),
                condition=~Q(document=''),
                name='uniq_client_document_tenant',
            ),
        ]
        indexes = [
            models.Index(fields=('brokerage', 'name')),
            models.Index(fields=('brokerage', 'client_type')),
            models.Index(fields=('created_by', 'name')),
        ]

    def clean(self):
        """Normalize the document and validate it according to client type."""
        super().clean()
        self.document = normalize_document(self.document)
        if not self.document:
            return
        if self.client_type == self.Type.INDIVIDUAL:
            validate_cpf(self.document)
        elif self.client_type == self.Type.COMPANY:
            try:
                validate_cnpj(self.document)
            except ValidationError as error:
                raise ValidationError({'document': INVALID_CNPJ_MESSAGE}) from error

    def save(self, *args, **kwargs):
        """Persist the client after normalizing and validating its document."""
        self.document = normalize_document(self.document)
        if self.document:
            if self.client_type == self.Type.INDIVIDUAL:
                validate_cpf(self.document)
            elif self.client_type == self.Type.COMPANY:
                validate_cnpj(self.document)
        return super().save(*args, **kwargs)

    def __str__(self):
        """Return the client's name or legal name for display."""
        return self.name
