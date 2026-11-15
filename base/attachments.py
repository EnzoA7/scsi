"""Shared attachment permissions, lookup, and detail-page context helpers."""

from django.contrib.contenttypes.models import ContentType
from django.http import Http404

from .forms import AttachmentUploadForm
from .models import Attachment

ATTACHMENT_ENTITY_TYPES = {
    'client': ('clients', 'Client'),
    'proposal': ('proposals', 'Proposal'),
    'policy': ('policies', 'Policy'),
    'claim': ('claims', 'Claim'),
}

DETAIL_URL_NAMES = {
    'client': 'clients:detail',
    'proposal': 'proposals:detail',
    'policy': 'policies:detail',
    'claim': 'claims:detail',
}


def get_attachment_entity_model(entity_type):
    """Return an allowed business model for an attachment route."""
    try:
        app_label, model_name = ATTACHMENT_ENTITY_TYPES[entity_type]
    except KeyError as error:
        raise Http404 from error

    from django.apps import apps

    return apps.get_model(app_label, model_name)


def get_scoped_attachment_entity(user, entity_type, object_id):
    """Resolve an entity through its existing tenant and role queryset."""
    model = get_attachment_entity_model(entity_type)
    try:
        return model.objects.for_user(user).get(pk=object_id)
    except model.DoesNotExist as error:
        raise Http404 from error


def can_manage_attachment_entity(user, entity):
    """Use the entity's existing write-permission rule for file uploads."""
    if not getattr(user, 'is_authenticated', False):
        return False
    if getattr(user, 'is_superuser', False):
        return False
    if (
        not getattr(user, 'brokerage_id', None)
        or entity.brokerage_id != user.brokerage_id
    ):
        return False
    if user.role == 'owner':
        return True

    model_label = entity._meta.label_lower
    if model_label == 'clients.client':
        return entity.created_by_id == user.pk
    if model_label == 'proposals.proposal':
        from proposals.views import _editable_by

        return _editable_by(user, entity) and entity.status != 'converted'
    if model_label == 'policies.policy':
        from policies.views import _editable_by

        return _editable_by(user, entity)
    if model_label == 'claims.claim':
        from claims.views import _can_manage

        return _can_manage(user, entity)
    return False


def can_access_attachment_entity(user, entity):
    """Check visibility using the model's established role-scoped queryset."""
    if not getattr(user, 'is_authenticated', False):
        return False
    if (
        not getattr(user, 'is_superuser', False)
        and entity.brokerage_id != getattr(user, 'brokerage_id', None)
    ):
        return False
    return entity.__class__.objects.for_user(user).filter(pk=entity.pk).exists()


def get_attachment_context(user, entity):
    """Build a tenant-scoped attachment list and upload form for a detail page."""
    content_type = ContentType.objects.get_for_model(entity)
    attachments = Attachment.objects.filter(
        brokerage_id=entity.brokerage_id,
        content_type=content_type,
        object_id=str(entity.pk),
    ).select_related('uploaded_by')
    return {
        'attachments': attachments,
        'attachment_upload_form': AttachmentUploadForm(),
        'can_upload_attachments': can_manage_attachment_entity(user, entity),
        'attachment_entity_type': entity._meta.model_name,
        'attachment_entity_id': entity.pk,
    }
