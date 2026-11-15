"""Validation rules for uploaded private attachments."""

from pathlib import Path
from zipfile import BadZipFile, ZIP_STORED, ZipFile

from django.core.exceptions import ValidationError
from django.utils.text import format_lazy
from django.utils.translation import gettext_lazy as _
from PIL import Image, UnidentifiedImageError

MAX_ATTACHMENT_SIZE = 10 * 1024 * 1024
MAX_ATTACHMENT_COUNT = 10
MAX_UPLOAD_SIZE = 50 * 1024 * 1024

ALLOWED_ATTACHMENT_EXTENSIONS = (
    'pdf',
    'jpg',
    'jpeg',
    'png',
    'gif',
    'webp',
    'txt',
    'csv',
    'doc',
    'docx',
    'xls',
    'xlsx',
    'ppt',
    'pptx',
    'odt',
    'ods',
    'odp',
)

_IMAGE_FORMATS = {
    'jpg': 'JPEG',
    'jpeg': 'JPEG',
    'png': 'PNG',
    'gif': 'GIF',
    'webp': 'WEBP',
}
_OFFICE_XML_DOCUMENTS = {
    'docx': 'word/document.xml',
    'xlsx': 'xl/workbook.xml',
    'pptx': 'ppt/presentation.xml',
}
_OPEN_DOCUMENT_MIMETYPES = {
    'odt': b'application/vnd.oasis.opendocument.text',
    'ods': b'application/vnd.oasis.opendocument.spreadsheet',
    'odp': b'application/vnd.oasis.opendocument.presentation',
}
_OLE_SIGNATURE = bytes.fromhex('D0CF11E0A1B11AE1')


def validate_attachment_file(uploaded_file):
    """Validate a supported attachment's size, extension, and basic signature."""
    if uploaded_file.size > MAX_ATTACHMENT_SIZE:
        raise ValidationError(
            format_lazy(
                _('Cada arquivo deve ter no máximo {max_size} MB.'),
                max_size=MAX_ATTACHMENT_SIZE // (1024 * 1024),
            ),
            code='attachment_too_large',
        )

    extension = Path(uploaded_file.name).suffix.lower().lstrip('.')
    if extension not in ALLOWED_ATTACHMENT_EXTENSIONS:
        raise ValidationError(
            _('Formato não permitido. Envie PDF, imagem, texto, CSV, documento Office ou documento Libre Office.'),
            code='unsupported_attachment_type',
        )

    uploaded_file.seek(0)
    header = uploaded_file.read(16)
    uploaded_file.seek(0)

    if extension == 'pdf' and not header.startswith(b'%PDF-'):
        raise ValidationError(
            _('O conteúdo do arquivo não corresponde a um PDF válido.'),
            code='invalid_attachment_signature',
        )

    expected_image_format = _IMAGE_FORMATS.get(extension)
    if expected_image_format:
        try:
            with Image.open(uploaded_file) as image:
                image.verify()
                if image.format != expected_image_format:
                    raise ValidationError(
                        _('O conteúdo do arquivo não corresponde à extensão informada.'),
                        code='invalid_attachment_signature',
                    )
        except (UnidentifiedImageError, OSError) as error:
            raise ValidationError(
                _('O conteúdo do arquivo não corresponde a uma imagem válida.'),
                code='invalid_attachment_signature',
            ) from error
        finally:
            uploaded_file.seek(0)

    if extension in ('doc', 'xls', 'ppt') and not header.startswith(_OLE_SIGNATURE):
        raise ValidationError(
            _('O conteúdo do arquivo não corresponde a um documento Office válido.'),
            code='invalid_attachment_signature',
        )

    expected_member = _OFFICE_XML_DOCUMENTS.get(extension)
    if expected_member:
        try:
            with ZipFile(uploaded_file) as office_file:
                if expected_member not in office_file.namelist():
                    raise ValidationError(
                        _('O conteúdo do arquivo não corresponde à extensão informada.'),
                        code='invalid_attachment_signature',
                    )
        except (BadZipFile, OSError) as error:
            raise ValidationError(
                _('O conteúdo do arquivo não corresponde a um documento Office válido.'),
                code='invalid_attachment_signature',
            ) from error
        finally:
            uploaded_file.seek(0)

    expected_mimetype = _OPEN_DOCUMENT_MIMETYPES.get(extension)
    if expected_mimetype:
        try:
            with ZipFile(uploaded_file) as document:
                members = document.infolist()
                if not members:
                    raise ValidationError(
                        _(
                            'O conteúdo do arquivo não corresponde a um '
                            'documento LibreOffice válido.'
                        ),
                        code='invalid_attachment_signature',
                    )

                mimetype_info = members[0]
                if (
                    mimetype_info.filename != 'mimetype'
                    or mimetype_info.compress_type != ZIP_STORED
                    or mimetype_info.file_size != len(expected_mimetype)
                    or 'content.xml' not in document.namelist()
                    or document.read('mimetype') != expected_mimetype
                ):
                    raise ValidationError(
                        _(
                            'O conteúdo do arquivo não corresponde a um '
                            'documento LibreOffice válido.'
                        ),
                        code='invalid_attachment_signature',
                    )
        except (
            BadZipFile,
            KeyError,
            NotImplementedError,
            OSError,
            RuntimeError,
        ) as error:
            raise ValidationError(
                _(
                    'O conteúdo do arquivo não corresponde a um '
                    'documento LibreOffice válido.'
                ),
                code='invalid_attachment_signature',
            ) from error
        finally:
            uploaded_file.seek(0)

    if extension in ('txt', 'csv'):
        uploaded_file.seek(0)
        if b'\x00' in uploaded_file.read(8192):
            uploaded_file.seek(0)
            raise ValidationError(
                _('O arquivo de texto contém dados inválidos.'),
                code='invalid_attachment_signature',
            )
        uploaded_file.seek(0)
