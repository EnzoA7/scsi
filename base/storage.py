"""Storage backends for files that must never be served through media URLs."""

from django.core.files.storage import FileSystemStorage
from django.utils.deconstruct import deconstructible


@deconstructible
class PrivateMediaStorage(FileSystemStorage):
    """Store files locally while requiring authorized views for downloads."""

    def url(self, name):
        """Prevent storage consumers from creating a public media URL."""
        raise ValueError('Private files must be served by an authorized view.')
