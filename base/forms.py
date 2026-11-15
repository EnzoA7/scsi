"""Forms for uploading private attachments."""

from django import forms
from django.core.exceptions import ValidationError
from django.utils.text import format_lazy
from django.utils.translation import gettext_lazy as _

from .validators import (
    ALLOWED_ATTACHMENT_EXTENSIONS,
    MAX_ATTACHMENT_COUNT,
    MAX_UPLOAD_SIZE,
    validate_attachment_file,
)


class MultipleFileInput(forms.ClearableFileInput):
    """Render a file input that accepts multiple uploads in one request."""

    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    """Validate each file supplied through a multiple-file input."""

    widget = MultipleFileInput

    def clean(self, data, initial=None):
        """Return validated uploaded files and enforce the per-request limits."""
        if not data:
            return super().clean(data, initial)

        files = data if isinstance(data, (list, tuple)) else [data]
        if len(files) > MAX_ATTACHMENT_COUNT:
            raise ValidationError(
                format_lazy(
                    _('Envie no máximo {max_count} arquivos por vez.'),
                    max_count=MAX_ATTACHMENT_COUNT,
                ),
                code='too_many_attachments',
            )

        cleaned_files = [
            forms.FileField.clean(
                self,
                uploaded_file,
                initial if index == 0 else None,
            )
            for index, uploaded_file in enumerate(files)
        ]
        if sum(uploaded_file.size for uploaded_file in cleaned_files) > MAX_UPLOAD_SIZE:
            raise ValidationError(
                format_lazy(
                    _('O tamanho total dos arquivos não pode ultrapassar {max_size} MB.'),
                    max_size=MAX_UPLOAD_SIZE // (1024 * 1024),
                ),
                code='upload_too_large',
            )
        return cleaned_files


class AttachmentUploadForm(forms.Form):
    """Validate multiple files before saving them as private attachments."""

    files = MultipleFileField(
        label='Arquivos',
        validators=[validate_attachment_file],
        widget=MultipleFileInput(
            attrs={
                'class': 'form-control',
                'id': 'attachment-files',
                'accept': ','.join(
                    f'.{extension}'
                    for extension in ALLOWED_ATTACHMENT_EXTENSIONS
                ),
            }
        ),
    )
