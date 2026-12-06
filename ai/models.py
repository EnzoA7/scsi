"""Per-user chat sessions and Markdown messages."""

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class ChatSessionQuerySet(models.QuerySet):
    """Restrict saved conversations to their owning user."""

    def for_user(self, user):
        """Return only sessions created by the authenticated user."""
        if not getattr(user, 'is_authenticated', False):
            return self.none()
        return self.filter(user=user)


class ChatSessionManager(models.Manager.from_queryset(ChatSessionQuerySet)):
    """Expose user ownership filtering on the chat session manager."""

    def for_user(self, user):
        """Return the conversations visible to the supplied user."""
        return self.get_queryset().for_user(user)


class ChatSession(models.Model):
    """A saved conversation owned by one authenticated user."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='ai_chat_sessions',
        verbose_name='usuário',
    )
    title = models.CharField(
        'título',
        max_length=180,
        default=_('Nova conversa'),
    )
    created_at = models.DateTimeField('criada em', auto_now_add=True)
    updated_at = models.DateTimeField('atualizada em', auto_now=True)

    objects = ChatSessionManager()

    class Meta:
        ordering = ('-updated_at', '-pk')
        verbose_name = 'sessão de chat'
        verbose_name_plural = 'sessões de chat'
        indexes = [
            models.Index(fields=('user', '-updated_at')),
        ]

    def __str__(self):
        """Return the session title for admin and relationship labels."""
        return self.title


class ChatMessage(models.Model):
    """One user prompt or assistant response stored as Markdown."""

    class Role(models.TextChoices):
        """Roles allowed in a persisted conversation."""

        USER = 'user', _('Usuário')
        ASSISTANT = 'assistant', _('Assistente')

    session = models.ForeignKey(
        ChatSession,
        on_delete=models.CASCADE,
        related_name='messages',
        verbose_name='sessão',
    )
    role = models.CharField('papel', max_length=9, choices=Role.choices)
    content = models.TextField('conteúdo em Markdown')
    created_at = models.DateTimeField('criada em', auto_now_add=True)
    updated_at = models.DateTimeField('atualizada em', auto_now=True)

    class Meta:
        ordering = ('created_at', 'pk')
        verbose_name = 'mensagem de chat'
        verbose_name_plural = 'mensagens de chat'
        indexes = [
            models.Index(fields=('session', 'created_at')),
        ]

    def __str__(self):
        """Return the message role and owning session title."""
        return f'{self.get_role_display()} · {self.session}'
