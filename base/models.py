"""Abstract timestamped and tenant-scoped models and query helpers."""

from django.db import models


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
