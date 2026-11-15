"""Authenticated upload and protected download views for private attachments."""

from django.contrib import messages
from django.contrib.auth.decorators import login_not_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.http import FileResponse, Http404, HttpResponseNotFound
from django.shortcuts import redirect
from django.utils.decorators import method_decorator
from django.views import View

from .attachments import (
    ATTACHMENT_ENTITY_TYPES,
    DETAIL_URL_NAMES,
    can_access_attachment_entity,
    can_manage_attachment_entity,
    get_scoped_attachment_entity,
)
from .forms import AttachmentUploadForm
from .models import Attachment


class AttachmentUploadView(LoginRequiredMixin, View):
    """Accept multiple validated files for a writable entity."""

    http_method_names = ('post',)

    def post(self, request, entity_type, object_id):
        """Validate and save files without allowing cross-tenant assignments."""
        entity = get_scoped_attachment_entity(
            request.user, entity_type, object_id
        )
        if not can_manage_attachment_entity(request.user, entity):
            raise Http404

        form = AttachmentUploadForm(request.POST, request.FILES)
        if not form.is_valid():
            messages.error(
                request,
                'Não foi possível anexar os arquivos: '
                + ' '.join(
                    error
                    for errors in form.errors.values()
                    for error in errors
                ),
            )
            return self._redirect(entity_type, entity.pk)

        content_type = ContentType.objects.get_for_model(entity)
        saved_files = []
        try:
            with transaction.atomic():
                for uploaded_file in form.cleaned_data['files']:
                    attachment = Attachment(
                        brokerage_id=entity.brokerage_id,
                        content_type=content_type,
                        object_id=entity.pk,
                        content_object=entity,
                        file=uploaded_file,
                        original_name=uploaded_file.name,
                        file_size=uploaded_file.size,
                        uploaded_by=request.user,
                    )
                    attachment.save()
                    saved_files.append(
                        (attachment.file.storage, attachment.file.name)
                    )
        except Exception:
            for storage, file_name in saved_files:
                storage.delete(file_name)
            raise

        messages.success(request, 'Arquivos anexados com sucesso.')
        return self._redirect(entity_type, entity.pk)

    def _redirect(self, entity_type, object_id):
        """Return the user to the detail page that owns the attachments."""
        return redirect(
            DETAIL_URL_NAMES[entity_type], pk=object_id
        )


@method_decorator(login_not_required, name='dispatch')
class AttachmentDownloadView(View):
    """Serve an attachment only after checking user, tenant, and entity scope."""

    def get(self, request, pk):
        """Stream a private file as an attachment or hide inaccessible records."""
        if not request.user.is_authenticated:
            return HttpResponseNotFound()

        try:
            attachment = Attachment.objects.for_user(request.user).get(pk=pk)
        except Attachment.DoesNotExist as error:
            raise Http404 from error

        entity_type = next(
            (
                entity_type
                for entity_type, (app_label, model_name)
                in ATTACHMENT_ENTITY_TYPES.items()
                if (
                    attachment.content_type.app_label == app_label
                    and attachment.content_type.model == model_name.lower()
                )
            ),
            None,
        )
        if entity_type is None:
            raise Http404

        entity = get_scoped_attachment_entity(
            request.user, entity_type, attachment.object_id
        )
        if (
            entity.brokerage_id != attachment.brokerage_id
            or not can_access_attachment_entity(request.user, entity)
        ):
            raise Http404

        try:
            private_file = attachment.file.open('rb')
        except (FileNotFoundError, OSError) as error:
            raise Http404 from error

        response = FileResponse(
            private_file,
            as_attachment=True,
            filename=attachment.original_name,
            content_type='application/octet-stream',
        )
        response['Cache-Control'] = 'private, no-store'
        response['X-Content-Type-Options'] = 'nosniff'
        return response
