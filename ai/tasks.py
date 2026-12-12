"""Celery tasks for entity summaries and persisted streaming chat."""

import logging

import redis
from celery import shared_task
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from langchain_core.messages import HumanMessage

from base.models import Notification
from .models import ChatMessage, ChatSession
from .services import (
    build_chat_agent,
    build_summary_graph,
    chat_history_messages,
    iter_chat_text_chunks,
    make_opencode_session_id,
)

logger = logging.getLogger(__name__)

SUMMARY_ENTITY_MODELS = {
    'client': ('clients.models', 'Client', 'clients:detail'),
    'proposal': ('proposals.models', 'Proposal', 'proposals:detail'),
    'policy': ('policies.models', 'Policy', 'policies:detail'),
    'claim': ('claims.models', 'Claim', 'claims:detail'),
    'deal': ('crm.models', 'Deal', 'crm:deal_detail'),
}


def _summary_entity_model(entity_type):
    """Resolve only the fixed list of supported summary entity models."""
    from importlib import import_module

    app_path, model_name, detail_route = SUMMARY_ENTITY_MODELS[entity_type]
    return getattr(import_module(app_path), model_name), detail_route


def _summary_lock_key(entity_type, entity_id, brokerage_id):
    """Return the idempotency key used while a summary is being generated."""
    return f'ai:summary:{brokerage_id}:{entity_type}:{entity_id}'


def _release_summary_lock(entity_type, entity_id, brokerage_id):
    """Release a queue lock without changing the outcome of completed work."""
    try:
        cache.delete(
            _summary_lock_key(entity_type, entity_id, brokerage_id)
        )
    except Exception:
        logger.warning(
            'Could not release AI summary queue lock (entity_type=%s).',
            entity_type,
        )


def _create_summary_notification(user, entity_type, entity_id, detail_route, failed=False):
    """Notify the requester when an entity summary succeeds or finally fails."""
    entity_title = {
        'client': 'cliente',
        'proposal': 'proposta',
        'policy': 'apólice',
        'claim': 'sinistro',
        'deal': 'negociação',
    }[entity_type]
    if failed:
        title = 'Não foi possível concluir a análise'
        message = f'A análise do {entity_title} falhou. Tente novamente mais tarde.'
    else:
        title = 'Resumo com IA concluído'
        message = f'O resumo do {entity_title} já está disponível.'
    Notification.objects.create(
        user=user,
        title=title,
        message=message,
        url=reverse(detail_route, args=(entity_id,)),
    )


@shared_task(
    bind=True,
    max_retries=2,
    name='ai.tasks.generate_entity_summary',
)
def generate_entity_summary(
    self,
    entity_type,
    entity_id,
    user_id,
    brokerage_id,
):
    """Generate, persist, and notify about a tenant-scoped entity summary."""
    terminal = False
    user_model = get_user_model()
    try:
        user = user_model.objects.filter(
            pk=user_id,
            brokerage_id=brokerage_id,
            is_active=True,
        ).first()
        if user is None or entity_type not in SUMMARY_ENTITY_MODELS:
            terminal = True
            return False

        model, detail_route = _summary_entity_model(entity_type)
        entity = model.objects.for_user(user).filter(
            brokerage_id=brokerage_id,
            pk=entity_id,
        ).first()
        if entity is None:
            terminal = True
            return False

        task_identity = self.request.id or (
            f'{brokerage_id}:{entity_type}:{entity_id}'
        )
        result = build_summary_graph(
            session_id=make_opencode_session_id('summary', task_identity),
        ).invoke({
            'entity_type': entity_type,
            'entity_id': entity_id,
            'brokerage_id': brokerage_id,
        })
        summary = result.get('summary', '').strip()
        if not summary:
            raise ValueError('The AI provider returned an empty summary.')

        with transaction.atomic():
            updated = model.objects.filter(
                brokerage_id=brokerage_id,
                pk=entity_id,
            ).update(ai_summary=summary, updated_at=timezone.now())
            if updated:
                _create_summary_notification(
                    user,
                    entity_type,
                    entity_id,
                    detail_route,
                )
        terminal = True
        return bool(updated)
    except Exception as error:
        if self.request.retries < self.max_retries:
            raise self.retry(
                exc=error,
                countdown=2 ** (self.request.retries + 1),
            )

        logger.error(
            'AI summary failed after retries (entity_type=%s, entity_id=%s).',
            entity_type,
            entity_id,
        )
        user = user_model.objects.filter(
            pk=user_id,
            brokerage_id=brokerage_id,
            is_active=True,
        ).first()
        if user is not None and entity_type in SUMMARY_ENTITY_MODELS:
            _, detail_route = _summary_entity_model(entity_type)
            _create_summary_notification(
                user,
                entity_type,
                entity_id,
                detail_route,
                failed=True,
            )
        terminal = True
        return False
    finally:
        if terminal:
            _release_summary_lock(entity_type, entity_id, brokerage_id)


def _redis_client():
    """Connect to the Redis instance already configured as Celery backend."""
    return redis.Redis.from_url(
        settings.CELERY_RESULT_BACKEND,
        decode_responses=True,
    )


def _publish_chat_event(client, stream_key, event_type, **data):
    """Append a named chat event to its short-lived Redis stream."""
    client.xadd(
        stream_key,
        {'type': event_type, **data},
        maxlen=10000,
        approximate=True,
    )


@shared_task(name='ai.tasks.generate_chat_response')
def generate_chat_response(user_message_id):
    """Generate and persist one answer while publishing incremental text."""
    user_message = ChatMessage.objects.select_related(
        'session__user'
    ).filter(
        pk=user_message_id,
        role=ChatMessage.Role.USER,
    ).first()
    if (
        user_message is None
        or not user_message.session.user.is_active
        or user_message.session.user.brokerage_id is None
    ):
        return False

    session = user_message.session
    user = session.user
    stream_key = f'chat:{user_message.pk}'
    client = _redis_client()
    chunks = []
    assistant_message = None
    try:
        history = list(
            ChatMessage.objects.filter(session=session)
            .exclude(pk=user_message.pk)
            .order_by('-created_at', '-pk')[:30]
        )
        history.reverse()
        conversation = chat_history_messages(history)
        conversation.append(HumanMessage(content=user_message.content))
        agent = build_chat_agent(
            user.brokerage_id,
            session_id=make_opencode_session_id(
                'chat',
                f'{user.brokerage_id}:{session.pk}',
            ),
        )
        for chunk in iter_chat_text_chunks(agent, conversation):
            chunks.append(chunk)
            _publish_chat_event(
                client,
                stream_key,
                'chunk',
                text=chunk,
            )

        answer = ''.join(chunks).strip()
        if not answer:
            answer = (
                'Não consegui gerar uma resposta com os dados disponíveis. '
                'Tente reformular sua pergunta.'
            )
        with transaction.atomic():
            assistant_message = ChatMessage.objects.create(
                session=session,
                role=ChatMessage.Role.ASSISTANT,
                content=answer,
            )
            ChatSession.objects.filter(pk=session.pk).update(
                updated_at=timezone.now()
            )
        _publish_chat_event(
            client,
            stream_key,
            'done',
            assistant_id=str(assistant_message.pk),
        )
        return True
    except Exception:
        logger.error(
            'AI chat response failed (user_message_id=%s).',
            user_message_id,
        )
        fallback = (
            'Não foi possível concluir a resposta agora. '
            'Tente novamente em instantes.'
        )
        with transaction.atomic():
            assistant_message = ChatMessage.objects.create(
                session=session,
                role=ChatMessage.Role.ASSISTANT,
                content=fallback,
            )
            ChatSession.objects.filter(pk=session.pk).update(
                updated_at=timezone.now()
            )
        _publish_chat_event(
            client,
            stream_key,
            'error',
            message=fallback,
            assistant_id=str(assistant_message.pk),
        )
        return False
    finally:
        try:
            client.expire(stream_key, 3600)
        finally:
            client.close()
