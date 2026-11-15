"""Abstract timestamped and tenant-scoped models and query helpers."""

import re
import uuid
from pathlib import Path

from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

from .storage import PrivateMediaStorage
from .validators import validate_attachment_file


class TenantQuerySet(models.QuerySet):
    """Queryset helpers for shared-schema tenant isolation."""

    def for_user(self, user):
        """Return only records belonging to the user's brokerage."""
        if not getattr(user, 'is_authenticated', False):
            return self.none()

        brokerage_id = getattr(user, 'brokerage_id', None)
        if getattr(user, 'is_superuser', False) and brokerage_id is None:
            return self
        if brokerage_id is None:
            return self.none()
        return self.filter(brokerage_id=brokerage_id)


class TenantManager(models.Manager.from_queryset(TenantQuerySet)):
    """Default manager exposing an explicit per-user tenant filter."""

    def for_user(self, user):
        """Expose the tenant-filtered queryset through the model manager."""
        return self.get_queryset().for_user(user)


class TimeStampedModel(models.Model):
    """Abstract timestamps shared by persisted business entities."""

    created_at = models.DateTimeField('criado em', auto_now_add=True)
    updated_at = models.DateTimeField('atualizado em', auto_now=True)

    class Meta:
        abstract = True


class TenantModel(TimeStampedModel):
    """Abstract base for business records owned by a brokerage."""

    brokerage = models.ForeignKey(
        'accounts.Brokerage',
        on_delete=models.PROTECT,
        related_name='%(app_label)s_%(class)s_records',
        verbose_name='corretora',
    )

    objects = TenantManager()

    class Meta:
        abstract = True


def attachment_upload_to(instance, filename):
    """Store an attachment under its tenant using an unguessable filename."""
    extension = Path(filename).suffix.lower()
    return (
        f'attachments/{instance.brokerage_id}/'
        f'{uuid.uuid4().hex}{extension}'
    )


def _safe_original_name(filename):
    """Keep a display-only filename without paths or control characters."""
    name = Path(filename.replace('\\', '/')).name
    name = re.sub(r'[\x00-\x1f\x7f]', '', name).strip()
    return name[:255] or 'arquivo'


class Attachment(TenantModel):
    """Private file attached to a supported tenant-owned business record."""

    content_type = models.ForeignKey(
        ContentType,
        on_delete=models.PROTECT,
        related_name='scsi_attachments',
        limit_choices_to=models.Q(
            models.Q(app_label='clients', model='client')
            | models.Q(app_label='proposals', model='proposal')
            | models.Q(app_label='policies', model='policy')
            | models.Q(app_label='claims', model='claim')
        ),
        verbose_name='tipo de cadastro',
    )
    object_id = models.PositiveBigIntegerField('cadastro relacionado')
    content_object = GenericForeignKey('content_type', 'object_id')
    file = models.FileField(
        'arquivo privado',
        upload_to=attachment_upload_to,
        storage=PrivateMediaStorage(),
        validators=[validate_attachment_file],
    )
    original_name = models.CharField('nome original', max_length=255)
    file_size = models.PositiveBigIntegerField('tamanho em bytes')
    uploaded_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        related_name='uploaded_attachments',
        verbose_name='enviado por',
    )

    class Meta:
        ordering = ('-created_at', '-pk')
        verbose_name = 'anexo'
        verbose_name_plural = 'anexos'
        indexes = [
            models.Index(
                fields=('brokerage', 'content_type', 'object_id'),
                name='base_attach_tenant_obj_idx',
            ),
            models.Index(
                fields=('brokerage', 'created_at'),
                name='base_attach_tenant_date_idx',
            ),
        ]

    def clean(self):
        """Require an allowed related model from the same brokerage."""
        super().clean()
        allowed_models = {
            ('clients', 'client'),
            ('proposals', 'proposal'),
            ('policies', 'policy'),
            ('claims', 'claim'),
        }
        if self.content_type_id and (
            self.content_type.app_label,
            self.content_type.model,
        ) not in allowed_models:
            raise ValidationError(
                {
                    'content_type': _(
                        'Selecione um cadastro compatível com anexos.'
                    )
                }
            )

        if self.content_type_id and self.object_id is not None:
            related_object = self.content_object
            if related_object is None:
                raise ValidationError({
                    'object_id': _('O cadastro relacionado não existe.')
                })
            if (
                self.brokerage_id is None
                or related_object.brokerage_id != self.brokerage_id
            ):
                raise ValidationError({
                    'object_id': _('O cadastro deve pertencer à mesma corretora.')
                })

        if (
            self.uploaded_by_id
            and self.brokerage_id is not None
            and self.uploaded_by.brokerage_id != self.brokerage_id
        ):
            raise ValidationError({
                'uploaded_by': _('O usuário deve pertencer à mesma corretora.')
            })

    def save(self, *args, **kwargs):
        """Persist a validated attachment and capture trusted file metadata."""
        if self.file:
            self.file_size = self.file.size
            if not self.original_name:
                self.original_name = _safe_original_name(self.file.name)
        self.original_name = _safe_original_name(self.original_name)
        self.full_clean()
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        """Delete the private file after its database row is removed."""
        storage = self.file.storage
        file_name = self.file.name
        result = super().delete(*args, **kwargs)
        if file_name:
            storage.delete(file_name)
        return result

    def __str__(self):
        """Return the display filename for this attachment."""
        return self.original_name
