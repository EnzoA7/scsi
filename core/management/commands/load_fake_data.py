"""Load repeatable, synthetic brokerage data for local demonstrations."""

from calendar import monthrange
from collections import Counter
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import Brokerage, User
from ai.models import ChatMessage, ChatSession
from base.models import Attachment, Notification
from claims.models import Claim
from clients.models import Client
from commissions.models import Commission, CommissionSplit
from commissions.services import record_policy_commission
from coverages.models import CoveredItem, Coverage
from crm.models import Deal, DealStageHistory, Pipeline
from endorsements.models import Endorsement
from insurers.models import Branch, InsuranceCompany
from partners.models import Agent, Producer
from policies.models import Policy
from proposals.models import Proposal
from renewals.models import Renewal


def _cnpj_for_seed(sequence):
    """Return a deterministic numeric CNPJ with valid check digits."""
    base = f'{sequence:012d}'
    first_weights = (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
    second_weights = (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)

    first_sum = sum(
        int(digit) * weight
        for digit, weight in zip(base, first_weights)
    )
    first_digit = 0 if first_sum % 11 < 2 else 11 - first_sum % 11
    partial = f'{base}{first_digit}'
    second_sum = sum(
        int(digit) * weight
        for digit, weight in zip(partial, second_weights)
    )
    second_digit = 0 if second_sum % 11 < 2 else 11 - second_sum % 11
    return f'{base}{first_digit}{second_digit}'


def _months_ago(reference, months):
    """Return the same day in a prior month, clamped to that month's length."""
    month_index = reference.year * 12 + reference.month - 1 - months
    year, month_index = divmod(month_index, 12)
    month = month_index + 1
    day = min(reference.day, monthrange(year, month)[1])
    return date(year, month, day)


def _timestamp_for(day):
    """Return a timezone-aware morning timestamp for a sample date."""
    return timezone.make_aware(datetime.combine(day, time(hour=9)))


def _backdate(instance, day):
    """Set creation and update timestamps without invoking auto_now fields."""
    timestamp = _timestamp_for(day)
    instance.__class__.objects.filter(pk=instance.pk).update(
        created_at=timestamp,
        updated_at=timestamp,
    )


def _demo_user(brokerage, brokerage_number, role, day):
    """Get or create one tenant user without changing existing credentials."""
    email = f'demo.{role}.{brokerage_number:02d}@example.test'
    full_name = f'Demonstração {role.title()} {brokerage_number:02d}'
    user, created = User.objects.get_or_create(
        email=email,
        defaults={
            'full_name': full_name,
            'brokerage': brokerage,
            'role': role,
            'date_joined': _timestamp_for(day),
        },
    )
    if user.brokerage_id != brokerage.pk or user.role != role:
        raise CommandError(
            f'A conta {email} já existe fora do tenant de demonstração esperado.'
        )
    if created:
        user.set_unusable_password()
        user.save(update_fields=('password',))
        _backdate(user, day)
    return user


def _attachment_for(entity, brokerage, uploaded_by, content_type, file_name, text, day):
    """Create one validated private text attachment unless it already exists."""
    existing = Attachment.objects.filter(
        brokerage=brokerage,
        content_type=content_type,
        object_id=entity.pk,
        original_name=file_name,
    ).first()
    if existing is not None:
        return existing, False

    content = text.encode('utf-8')
    attachment = Attachment(
        brokerage=brokerage,
        content_type=content_type,
        object_id=entity.pk,
        file=ContentFile(content, name=file_name),
        original_name=file_name,
        file_size=len(content),
        uploaded_by=uploaded_by,
    )
    try:
        attachment.save()
        _backdate(attachment, day)
    except Exception:
        if attachment.file.name:
            attachment.file.storage.delete(attachment.file.name)
        raise
    return attachment, True


def _seed_brokerage(brokerage_number, months, today, include_attachments, files):
    """Populate one tenant with a 24-month sample business lifecycle."""
    anchor_date = _months_ago(today, months - 1)
    cnpj = _cnpj_for_seed(990_000_000_000 + brokerage_number)
    trade_name = f'Demonstração SCSI {brokerage_number:02d}'
    brokerage, brokerage_created = Brokerage.objects.get_or_create(
        cnpj=cnpj,
        defaults={
            'name': f'{trade_name} Serviços de Seguros Ltda.',
            'trade_name': trade_name,
            'email': f'contato.{brokerage_number:02d}@example.test',
            'phone': '(11) 4000-0000',
        },
    )
    if brokerage.trade_name != trade_name:
        raise CommandError(
            f'O CNPJ sintético {cnpj} já pertence a outra corretora.'
        )
    if brokerage_created:
        _backdate(brokerage, anchor_date)

    owner = _demo_user(
        brokerage, brokerage_number, User.Role.OWNER, anchor_date
    )
    agent_user = _demo_user(
        brokerage, brokerage_number, User.Role.AGENT, anchor_date
    )
    producer_user = _demo_user(
        brokerage, brokerage_number, User.Role.PRODUCER, anchor_date
    )

    agent, _ = Agent.objects.get_or_create(
        brokerage=brokerage,
        name=f'Agente de demonstração {brokerage_number:02d}',
        defaults={
            'email': agent_user.email,
            'commission_percent': 10,
            'user': agent_user,
        },
    )
    producer, _ = Producer.objects.get_or_create(
        brokerage=brokerage,
        name=f'Produtor de demonstração {brokerage_number:02d}',
        defaults={
            'agent': agent,
            'email': producer_user.email,
            'commission_percent': 5,
            'user': producer_user,
        },
    )

    insurer, _ = InsuranceCompany.objects.get_or_create(
        brokerage=brokerage,
        cnpj=_cnpj_for_seed(980_000_000_000 + brokerage_number),
        defaults={
            'name': f'Seguradora de Demonstração {brokerage_number:02d}',
            'contact_name': 'Equipe de demonstração',
            'email': f'seguradora.{brokerage_number:02d}@example.test',
        },
    )
    branches = []
    for branch_name, description in (
        ('Automóvel', 'Seguro de automóvel para demonstração.'),
        ('Residencial', 'Seguro residencial para demonstração.'),
    ):
        branch, _ = Branch.objects.get_or_create(
            brokerage=brokerage,
            name=branch_name,
            defaults={'description': description},
        )
        branches.append(branch)

    pipeline = Pipeline.objects.filter(
        brokerage=brokerage,
        is_default=True,
    ).first()
    if pipeline is None:
        pipeline = Pipeline.objects.create(
            brokerage=brokerage,
            name='Pipeline de demonstração',
            is_default=True,
        )
        from crm.services import create_default_stages

        create_default_stages(pipeline)
    stages = list(pipeline.stages.order_by('order', 'pk'))
    if not stages:
        raise CommandError(
            f'A corretora {trade_name} não possui etapas de pipeline.'
        )

    demo_deals = []
    for stage_index, stage in enumerate(stages):
        for case_index in range(2):
            deal_offset = (stage_index * 2 + case_index) % months
            deal_date = _months_ago(today, deal_offset)
            title = (
                f'Demonstração {brokerage_number:02d} · '
                f'{stage_index + 1}.{case_index + 1} · {stage.name}'
            )
            deal, created = Deal.objects.get_or_create(
                brokerage=brokerage,
                title=title,
                defaults={
                    'client': None,
                    'stage': stage,
                    'position': case_index,
                    'insurance_company': insurer,
                    'branch': branches[(stage_index + case_index) % len(branches)],
                    'agent': agent,
                    'producer': producer,
                    'value': 15_000 + (stage_index * 1_250),
                    'expected_close_date': deal_date + timedelta(days=30),
                    'description': (
                        'Oportunidade sintética para demonstrar o funil '
                        'e os filtros do CRM.'
                    ),
                    'created_by': owner,
                },
            )
            if created:
                _backdate(deal, deal_date)
                DealStageHistory.objects.filter(
                    deal=deal,
                    from_stage__isnull=True,
                ).update(moved_at=_timestamp_for(deal_date))
            demo_deals.append(deal)

    client_content_type = ContentType.objects.get_for_model(Client)
    policy_content_type = ContentType.objects.get_for_model(Policy)
    created_counts = Counter()
    proposal_statuses = (
        Proposal.Status.CONVERTED,
        Proposal.Status.SUBMITTED,
        Proposal.Status.REJECTED,
    )
    item_types = (
        CoveredItem.Type.VEHICLE,
        CoveredItem.Type.REAL_ESTATE,
        CoveredItem.Type.OTHER,
    )
    claim_statuses = (
        Claim.Status.OPEN,
        Claim.Status.IN_ANALYSIS,
        Claim.Status.APPROVED,
        Claim.Status.PAID,
    )
    renewal_statuses = (
        Renewal.Status.PENDING,
        Renewal.Status.SCHEDULED,
        Renewal.Status.DONE,
        Renewal.Status.CANCELED,
    )

    for month_offset in range(months):
        sample_date = _months_ago(today, month_offset)
        branch = branches[month_offset % len(branches)]
        client_name = (
            f'Cliente de demonstração {brokerage_number:02d}-'
            f'{month_offset + 1:02d}'
        )
        client, client_created = Client.objects.get_or_create(
            brokerage=brokerage,
            name=client_name,
            defaults={
                'client_type': (
                    Client.Type.INDIVIDUAL
                    if month_offset % 2 == 0
                    else Client.Type.COMPANY
                ),
                'email': (
                    f'cliente.{brokerage_number:02d}.'
                    f'{month_offset + 1:02d}@example.test'
                ),
                'phone': '(11) 3000-0000',
                'birthdate': _months_ago(sample_date, 300),
                'address': 'Endereço fictício para demonstração.',
                'notes': 'Registro sintético; não corresponde a uma pessoa real.',
                'created_by': owner,
            },
        )
        if client_created:
            _backdate(client, sample_date)
            created_counts['clients'] += 1

        deal = demo_deals[month_offset % len(demo_deals)]
        proposal_number = (
            f'DEMO{brokerage_number:02d}-PROP-{month_offset + 1:02d}'
        )
        proposal_status = proposal_statuses[month_offset % len(proposal_statuses)]
        proposal, proposal_created = Proposal.objects.get_or_create(
            brokerage=brokerage,
            number=proposal_number,
            defaults={
                'client': client,
                'deal': deal,
                'insurance_company': insurer,
                'branch': branch,
                'agent': agent,
                'producer': producer,
                'status': proposal_status,
                'base_premium': 1_200 + (month_offset * 75),
                'commission_rate': 12 + (month_offset % 5),
                'start_date': sample_date,
                'end_date': sample_date + timedelta(days=365),
                'notes': 'Proposta sintética gerada para demonstração.',
                'created_by': owner,
            },
        )
        if proposal_created:
            _backdate(proposal, sample_date)
            created_counts['proposals'] += 1

        item_title = (
            f'Bem segurado de demonstração '
            f'{brokerage_number:02d}-{month_offset + 1:02d}'
        )
        proposal_item, item_created = CoveredItem.objects.get_or_create(
            brokerage=brokerage,
            proposal=proposal,
            title=item_title,
            defaults={
                'item_type': item_types[month_offset % len(item_types)],
                'description': 'Item sintético de demonstração.',
                'insured_value': 50_000 + (month_offset * 2_500),
                'attributes': {
                    'demonstration': True,
                    'reference_month': sample_date.isoformat(),
                },
            },
        )
        if item_created:
            _backdate(proposal_item, sample_date)
            coverage = Coverage.objects.create(
                brokerage=brokerage,
                covered_item=proposal_item,
                name='Cobertura compreensiva',
                description='Cobertura fictícia para testes de interface.',
                insured_amount=proposal_item.insured_value,
            )
            _backdate(coverage, sample_date)
            created_counts['covered_items'] += 1

        if include_attachments:
            attachment, created = _attachment_for(
                client,
                brokerage,
                owner,
                client_content_type,
                f'demo-cliente-{brokerage_number:02d}-{month_offset + 1:02d}.txt',
                (
                    f'Registro fictício de demonstração: {client_name}.\n'
                    f'Corretora: {trade_name}.\n'
                ),
                sample_date,
            )
            if created:
                files.append((attachment.file.storage, attachment.file.name))
                created_counts['attachments'] += 1

        if proposal_status != Proposal.Status.CONVERTED:
            continue

        policy_number = f'DEMO{brokerage_number:02d}-AP-{month_offset + 1:02d}'
        policy, policy_created = Policy.objects.get_or_create(
            brokerage=brokerage,
            number=policy_number,
            defaults={
                'proposal': proposal,
                'client': client,
                'insurance_company': insurer,
                'branch': branch,
                'agent': agent,
                'producer': producer,
                'premium': proposal.base_premium,
                'commission_rate': proposal.commission_rate,
                'start_date': sample_date,
                'end_date': sample_date + timedelta(days=365),
                'status': (
                    Policy.Status.ACTIVE
                    if sample_date + timedelta(days=365) >= today
                    else Policy.Status.EXPIRED
                ),
                'created_by': owner,
            },
        )
        if policy_created:
            _backdate(policy, sample_date)
            created_counts['policies'] += 1

        policy_item, policy_item_created = CoveredItem.objects.get_or_create(
            brokerage=brokerage,
            policy=policy,
            title=item_title,
            defaults={
                'item_type': proposal_item.item_type,
                'description': proposal_item.description,
                'insured_value': proposal_item.insured_value,
                'attributes': proposal_item.attributes,
            },
        )
        if policy_item_created:
            _backdate(policy_item, sample_date)
            coverage = Coverage.objects.create(
                brokerage=brokerage,
                covered_item=policy_item,
                name='Cobertura compreensiva',
                description='Cobertura fictícia para testes de interface.',
                insured_amount=policy_item.insured_value,
            )
            _backdate(coverage, sample_date)
            created_counts['covered_items'] += 1

        commission_missing = not Commission.objects.filter(
            policy=policy
        ).exists()
        commission = record_policy_commission(policy)
        if policy_created or commission_missing:
            if month_offset % 2 == 0:
                paid_at = _timestamp_for(
                    min(today, sample_date + timedelta(days=30))
                )
                commission.status = Commission.Status.PAID
                commission.paid_at = paid_at
                commission.save(update_fields=('status', 'paid_at'))
                for split in CommissionSplit.objects.filter(
                    commission=commission
                ):
                    split.status = CommissionSplit.Status.PAID
                    split.paid_at = paid_at
                    split.save(update_fields=('status', 'paid_at'))
            _backdate(commission, sample_date)
            for split in CommissionSplit.objects.filter(commission=commission):
                _backdate(split, sample_date)

        if include_attachments:
            attachment, created = _attachment_for(
                policy,
                brokerage,
                owner,
                policy_content_type,
                f'demo-apolice-{brokerage_number:02d}-{month_offset + 1:02d}.txt',
                (
                    f'Resumo sintético da apólice {policy.number}.\n'
                    f'Cliente: {client_name}.\n'
                ),
                sample_date,
            )
            if created:
                files.append((attachment.file.storage, attachment.file.name))
                created_counts['attachments'] += 1

        if month_offset % 6 == 0:
            claim_status = claim_statuses[
                (month_offset // 6) % len(claim_statuses)
            ]
            claim_number = (
                f'DEMO{brokerage_number:02d}-SIN-{month_offset + 1:02d}'
            )
            claim, claim_created = Claim.objects.get_or_create(
                brokerage=brokerage,
                number=claim_number,
                defaults={
                    'policy': policy,
                    'covered_item': policy_item,
                    'status': claim_status,
                    'occurrence_date': sample_date + timedelta(days=60),
                    'description': 'Ocorrência sintética para demonstração.',
                    'estimated_amount': 2_000 + (month_offset * 150),
                    'approved_amount': (
                        1_800 + (month_offset * 100)
                        if claim_status in (
                            Claim.Status.APPROVED,
                            Claim.Status.PAID,
                        )
                        else None
                    ),
                    'created_by': owner,
                },
            )
            if claim_created:
                _backdate(claim, sample_date + timedelta(days=60))
                created_counts['claims'] += 1

        if month_offset % 6 == 3:
            endorsement_number = (
                f'DEMO{brokerage_number:02d}-END-{month_offset + 1:02d}'
            )
            endorsement, endorsement_created = Endorsement.objects.get_or_create(
                brokerage=brokerage,
                number=endorsement_number,
                defaults={
                    'policy': policy,
                    'kind': 'Ajuste de cobertura',
                    'effective_date': sample_date + timedelta(days=90),
                    'description': 'Endosso sintético para demonstração.',
                    'premium_delta': 125,
                    'created_by': owner,
                },
            )
            if endorsement_created:
                _backdate(endorsement, sample_date + timedelta(days=90))
                created_counts['endorsements'] += 1

        if month_offset % 6 == 0:
            renewal_status = renewal_statuses[
                (month_offset // 6) % len(renewal_statuses)
            ]
            renewal, renewal_created = Renewal.objects.get_or_create(
                brokerage=brokerage,
                policy=policy,
                defaults={
                    'renewal_date': policy.end_date - timedelta(days=30),
                    'new_end_date': policy.end_date + timedelta(days=365),
                    'new_premium': policy.premium * Decimal('1.05'),
                    'status': renewal_status,
                    'notes': 'Renovação sintética para demonstração.',
                    'created_by': owner,
                },
            )
            if renewal_created:
                _backdate(
                    renewal,
                    policy.end_date - timedelta(days=30),
                )
                created_counts['renewals'] += 1

    for user in (owner, agent_user, producer_user):
        session_title = f'Conversa de demonstração · {trade_name}'
        session, session_created = ChatSession.objects.get_or_create(
            user=user,
            title=session_title,
        )
        if session_created:
            _backdate(session, anchor_date)
            created_counts['chat_sessions'] += 1
        messages = (
            (
                ChatMessage.Role.USER,
                'Quais oportunidades e apólices merecem atenção neste período?',
            ),
            (
                ChatMessage.Role.ASSISTANT,
                '## Visão de demonstração\n\n'
                'Revise as propostas pendentes, os vencimentos e as etapas '
                'do funil. Estes registros são sintéticos.',
            ),
        )
        for role, content in messages:
            message, message_created = ChatMessage.objects.get_or_create(
                session=session,
                role=role,
                content=content,
            )
            if message_created:
                _backdate(message, anchor_date)
                created_counts['chat_messages'] += 1

        notification_title = f'Demonstração carregada · {trade_name}'
        notification, notification_created = Notification.objects.get_or_create(
            user=user,
            title=notification_title,
            defaults={
                'message': (
                    'A corretora sintética está pronta para navegar '
                    'pelos cenários de demonstração.'
                ),
                'url': '/dashboard/',
            },
        )
        if notification_created:
            _backdate(notification, anchor_date)
            created_counts['notifications'] += 1

    return created_counts


class Command(BaseCommand):
    """Create repeatable synthetic tenants and workflows for demonstrations."""

    help = 'Carrega dados fictícios de demonstração sem apagar registros.'

    def add_arguments(self, parser):
        """Register tenant-count, history-length, and safety options."""
        parser.add_argument(
            '--brokerages',
            type=int,
            default=3,
            help='Número de corretoras sintéticas (1 a 20; padrão: 3).',
        )
        parser.add_argument(
            '--months',
            type=int,
            default=24,
            help='Meses de histórico (1 a 60; padrão: 24).',
        )
        parser.add_argument(
            '--skip-attachments',
            action='store_true',
            help='Não grava os pequenos arquivos privados de demonstração.',
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='Permite executar com DEBUG=False; evite em produção.',
        )

    def handle(self, *args, **options):
        """Seed tenants atomically and remove newly written files on failure."""
        brokerage_count = options['brokerages']
        months = options['months']
        if not 1 <= brokerage_count <= 20:
            raise CommandError('--brokerages deve estar entre 1 e 20.')
        if not 1 <= months <= 60:
            raise CommandError('--months deve estar entre 1 e 60.')
        if not settings.DEBUG and not options['force']:
            raise CommandError(
                'A carga está bloqueada com DEBUG=False; use somente em '
                'ambiente descartável e informe --force se realmente necessário.'
            )

        today = timezone.localdate()
        files = []
        total_counts = Counter()
        try:
            with transaction.atomic():
                for brokerage_number in range(1, brokerage_count + 1):
                    counts = _seed_brokerage(
                        brokerage_number=brokerage_number,
                        months=months,
                        today=today,
                        include_attachments=not options['skip_attachments'],
                        files=files,
                    )
                    total_counts.update(counts)
        except Exception:
            for storage, file_name in reversed(files):
                storage.delete(file_name)
            raise

        self.stdout.write(
            self.style.SUCCESS(
                'Carga de demonstração concluída: '
                f'{brokerage_count} corretora(s), {months} mês(es).'
            )
        )
        if total_counts:
            summary = ', '.join(
                f'{count} {label}'
                for label, count in sorted(total_counts.items())
            )
            self.stdout.write(f'Registros criados nesta execução: {summary}.')
