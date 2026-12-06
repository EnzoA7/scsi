"""Authenticated views for summary requests and AI chat sessions."""

import json
import logging
import time

import redis
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import JsonResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import DetailView, TemplateView

from .models import ChatMessage, ChatSession

logger = logging.getLogger(__name__)

SUMMARY_MODELS = {
    'client': 'clients.Client',
    'proposal': 'proposals.Proposal',
    'policy': 'policies.Policy',
    'claim': 'claims.Claim',
    'deal': 'crm.Deal',
}


def _summary_model(entity_type):
    """Resolve only supported entity models for AI summary requests."""
    from django.apps import apps

    model_path = SUMMARY_MODELS.get(entity_type)
    return apps.get_model(model_path) if model_path else None


def _require_brokerage(user):
    """Reject AI operations for accounts without an active tenant context."""
    if not user.brokerage_id:
        raise PermissionDenied


class EntitySummaryRequestView(LoginRequiredMixin, View):
    """Queue a tenant-scoped summary without waiting for the language model."""

    def post(self, request, entity_type, pk):
        """Validate visibility, deduplicate, and enqueue a summary task."""
        _require_brokerage(request.user)
        model = _summary_model(entity_type)
        if model is None or not callable(
            getattr(model.objects, 'for_user', None)
        ):
            return JsonResponse(
                {'queued': False, 'error': 'Tipo de cadastro não disponível.'},
                status=404,
            )

        entity = get_object_or_404(
            model.objects.for_user(request.user).filter(
                brokerage_id=request.user.brokerage_id
            ),
            pk=pk,
        )
        lock_key = (
            f'ai:summary:{request.user.brokerage_id}:{entity_type}:{entity.pk}'
        )
        try:
            acquired = cache.add(lock_key, 'queued', timeout=1800)
        except Exception:
            logger.warning(
                'AI summary queue unavailable for entity_type=%s.',
                entity_type,
            )
            return JsonResponse(
                {
                    'queued': False,
                    'error': 'O serviço de IA está indisponível. Tente novamente.',
                },
                status=503,
            )
        if not acquired:
            return JsonResponse(
                {'queued': True, 'already_queued': True},
                status=202,
            )
        try:
            from .tasks import generate_entity_summary

            generate_entity_summary.delay(
                entity_type,
                entity.pk,
                request.user.pk,
                request.user.brokerage_id,
            )
        except Exception:
            try:
                cache.delete(lock_key)
            except Exception:
                logger.warning('Could not release an AI summary queue lock.')
            return JsonResponse(
                {
                    'queued': False,
                    'error': 'Não foi possível iniciar a análise. Tente novamente.',
                },
                status=503,
            )
        return JsonResponse(
            {'queued': True, 'entity_id': entity.pk},
            status=202,
        )


class ChatView(LoginRequiredMixin, TemplateView):
    """Show the current user's saved chats and an empty conversation state."""

    template_name = 'ai/chat.html'

    def dispatch(self, request, *args, **kwargs):
        """Require a brokerage because every chat tool is tenant-scoped."""
        if request.user.is_authenticated:
            _require_brokerage(request.user)
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        """Provide only sessions owned by the current user."""
        context = super().get_context_data(**kwargs)
        context.update({
            'sessions': ChatSession.objects.for_user(
                self.request.user
            ).order_by('-updated_at', '-pk'),
            'active_session': None,
            'chat_messages': (),
        })
        return context


class ChatSessionCreateView(LoginRequiredMixin, View):
    """Create a saved chat session for the signed-in user."""

    def post(self, request):
        """Create and open a new conversation in the user's own session list."""
        _require_brokerage(request.user)
        session = ChatSession.objects.create(
            user=request.user,
            title='Nova conversa',
        )
        messages.success(request, 'Nova conversa criada.')
        return redirect('ai:session_detail', pk=session.pk)


class ChatSessionDetailView(LoginRequiredMixin, DetailView):
    """Render a saved chat and its recent messages for their owner."""

    model = ChatSession
    template_name = 'ai/chat.html'
    context_object_name = 'active_session'

    def dispatch(self, request, *args, **kwargs):
        """Require an active tenant context for every chat screen."""
        if request.user.is_authenticated:
            _require_brokerage(request.user)
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        """Prevent users from opening another user's conversation."""
        return ChatSession.objects.for_user(self.request.user)

    def get_context_data(self, **kwargs):
        """Load a bounded history and the user's other saved conversations."""
        context = super().get_context_data(**kwargs)
        recent_messages = list(
            self.object.messages.order_by('-created_at', '-pk')[:100]
        )
        recent_messages.reverse()
        context.update({
            'sessions': ChatSession.objects.for_user(
                self.request.user
            ).order_by('-updated_at', '-pk'),
            'chat_messages': recent_messages,
        })
        return context


class ChatSessionDeleteView(LoginRequiredMixin, View):
    """Delete one saved chat and its messages, only for its owner."""

    def post(self, request, pk):
        """Delete the selected conversation and return to the chat index."""
        _require_brokerage(request.user)
        session = get_object_or_404(
            ChatSession.objects.for_user(request.user),
            pk=pk,
        )
        session.delete()
        messages.success(request, 'Conversa excluída.')
        return redirect('ai:chat')


class ChatMessageCreateView(LoginRequiredMixin, View):
    """Save a user message and queue its streamed assistant response."""

    max_prompt_length = 6000

    def post(self, request, pk):
        """Persist a prompt, then return immediately with its SSE stream URL."""
        _require_brokerage(request.user)
        session = get_object_or_404(
            ChatSession.objects.for_user(request.user),
            pk=pk,
        )
        content = request.POST.get('content', '').strip()
        if not content:
            return JsonResponse(
                {'queued': False, 'error': 'Escreva uma pergunta antes de enviar.'},
                status=400,
            )
        if len(content) > self.max_prompt_length:
            return JsonResponse(
                {
                    'queued': False,
                    'error': 'A pergunta deve ter no máximo 6.000 caracteres.',
                },
                status=400,
            )

        with transaction.atomic():
            user_message = ChatMessage.objects.create(
                session=session,
                role=ChatMessage.Role.USER,
                content=content,
            )
            now = timezone.now()
            updates = {'updated_at': now}
            if session.title == 'Nova conversa':
                updates['title'] = ' '.join(content.split())[:180]
            ChatSession.objects.filter(pk=session.pk).update(**updates)

        try:
            from .tasks import generate_chat_response

            generate_chat_response.delay(user_message.pk)
        except Exception:
            user_message.delete()
            return JsonResponse(
                {
                    'queued': False,
                    'error': 'O serviço de IA está indisponível. Tente novamente.',
                },
                status=503,
            )

        return JsonResponse(
            {
                'queued': True,
                'message_id': user_message.pk,
                'stream_url': reverse('ai:stream', args=(user_message.pk,)),
            },
            status=202,
        )

class ChatStreamView(LoginRequiredMixin, View):
    """Relay persisted Redis stream events to the authorized browser session."""

    def get(self, request, pk):
        """Authorize the user message before opening the Redis event stream."""
        _require_brokerage(request.user)
        user_message = get_object_or_404(
            ChatMessage.objects.filter(
                session__user=request.user,
                role=ChatMessage.Role.USER,
            ).select_related('session'),
            pk=pk,
        )
        response = StreamingHttpResponse(
            self._events(
                user_message.pk,
                request.headers.get('Last-Event-ID', '0-0'),
            ),
            content_type='text/event-stream; charset=utf-8',
        )
        response['Cache-Control'] = 'no-cache, no-store'
        response['X-Accel-Buffering'] = 'no'
        return response

    @staticmethod
    def _events(message_id, last_id='0-0'):
        """Read Redis stream entries until the assistant finishes or fails."""
        client = redis.Redis.from_url(
            settings.CELERY_RESULT_BACKEND,
            decode_responses=True,
        )
        stream_key = f'chat:{message_id}'
        deadline = time.monotonic() + 600
        try:
            yield ': conexão estabelecida\n\n'
            while time.monotonic() < deadline:
                entries = client.xread(
                    {stream_key: last_id},
                    count=100,
                    block=10000,
                )
                if not entries:
                    yield ': keep-alive\n\n'
                    continue
                for _, stream_entries in entries:
                    for entry_id, fields in stream_entries:
                        last_id = entry_id
                        event_type = fields.get('type', 'chunk')
                        payload = {
                            key: value
                            for key, value in fields.items()
                            if key != 'type'
                        }
                        yield (
                            f'id: {entry_id}\n'
                            f'event: {event_type}\n'
                            f'data: {json.dumps(payload, ensure_ascii=False)}\n\n'
                        )
                        if event_type in ('done', 'error'):
                            return
            yield (
                'event: error\n'
                'data: {"message":"A resposta demorou mais que o esperado."}\n\n'
            )
        except redis.RedisError:
            yield (
                'event: error\n'
                'data: {"message":"Não foi possível receber a resposta agora."}\n\n'
            )
        finally:
            client.close()
