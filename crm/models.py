"""Tenant-scoped sales pipelines, stages, and insurance deals."""

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from base.models import TenantModel, TenantQuerySet


validate_hex_color = RegexValidator(
    regex=r'^#[0-9A-Fa-f]{6}$',
    message=_('Informe uma cor hexadecimal no formato #RRGGBB.'),
)


class Pipeline(TenantModel):
    """A customizable sales funnel belonging to one brokerage."""

    name = models.CharField('nome', max_length=120)
    is_default = models.BooleanField('pipeline padrão', default=False)

    class Meta:
        ordering = ('name', 'pk')
        verbose_name = 'pipeline'
        verbose_name_plural = 'pipelines'
        constraints = [
            models.UniqueConstraint(
                fields=('brokerage',),
                condition=Q(is_default=True),
                name='uniq_default_pipeline_per_brokerage',
            ),
        ]
        indexes = [models.Index(fields=('brokerage', 'name'))]

    def save(self, *args, **kwargs):
        """Validate a pipeline before it is persisted."""
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        """Return the pipeline name for relationship labels."""
        return self.name


class PipelineStage(TenantModel):
    """An ordered, color-coded stage in a brokerage pipeline."""

    pipeline = models.ForeignKey(
        Pipeline,
        on_delete=models.CASCADE,
        related_name='stages',
        verbose_name='pipeline',
    )
    name = models.CharField('nome', max_length=100)
    color = models.CharField(
        'cor',
        max_length=7,
        default='#3454D1',
        validators=[validate_hex_color],
    )
    order = models.PositiveIntegerField('ordem', default=0)
    is_won = models.BooleanField('etapa ganha', default=False)
    is_lost = models.BooleanField('etapa perdida', default=False)

    class Meta:
        ordering = ('order', 'pk')
        verbose_name = 'etapa do pipeline'
        verbose_name_plural = 'etapas do pipeline'
        constraints = [
            models.CheckConstraint(
                condition=~Q(is_won=True, is_lost=True),
                name='pipeline_stage_not_won_and_lost',
            ),
        ]
        indexes = [
            models.Index(fields=('brokerage', 'pipeline', 'order')),
        ]

    def clean(self):
        """Ensure the stage and its pipeline belong to the same brokerage."""
        super().clean()
        if (
            self.pipeline_id
            and self.brokerage_id
            and self.pipeline.brokerage_id != self.brokerage_id
        ):
            raise ValidationError({
                'pipeline': _('Selecione um pipeline da sua corretora.')
            })
        if self.is_won and self.is_lost:
            raise ValidationError({
                'is_lost': _('Uma etapa não pode ser ganha e perdida ao mesmo tempo.')
            })

    def save(self, *args, **kwargs):
        """Validate stage ownership, color, and terminal flags before saving."""
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        """Return the stage name for relationship labels."""
        return self.name


class DealQuerySet(TenantQuerySet):
    """Restrict deals to the records assigned to a user's commercial role."""

    def for_user(self, user):
        """Return brokerage deals visible to an owner, agent, or producer."""
        queryset = super().for_user(user)
        if not getattr(user, 'is_authenticated', False):
            return queryset.none()
        if getattr(user, 'is_superuser', False) or getattr(
            user, 'role', None
        ) == 'owner':
            return queryset
        if getattr(user, 'role', None) == 'agent':
            return queryset.filter(
                Q(created_by=user)
                | Q(agent__user=user)
                | Q(producer__agent__user=user)
            ).distinct()
        if getattr(user, 'role', None) == 'producer':
            return queryset.filter(
                Q(created_by=user) | Q(producer__user=user)
            ).distinct()
        return queryset.none()


class DealManager(models.Manager.from_queryset(DealQuerySet)):
    """Expose role-aware deal filtering through the model manager."""

    def for_user(self, user):
        """Return only deals visible to the supplied user."""
        return self.get_queryset().for_user(user)


class Deal(TenantModel):
    """A brokerage sales opportunity tracked through a pipeline."""

    client = models.ForeignKey(
        'clients.Client',
        on_delete=models.PROTECT,
        related_name='deals',
        verbose_name='cliente',
        null=True,
        blank=True,
    )
    title = models.CharField('negociação', max_length=200)
    stage = models.ForeignKey(
        PipelineStage,
        on_delete=models.PROTECT,
        related_name='deals',
        verbose_name='etapa',
    )
    position = models.PositiveIntegerField('posição', default=0)
    insurance_company = models.ForeignKey(
        'insurers.InsuranceCompany',
        on_delete=models.PROTECT,
        related_name='deals',
        verbose_name='seguradora',
        null=True,
        blank=True,
    )
    branch = models.ForeignKey(
        'insurers.Branch',
        on_delete=models.PROTECT,
        related_name='deals',
        verbose_name='ramo',
        null=True,
        blank=True,
    )
    agent = models.ForeignKey(
        'partners.Agent',
        on_delete=models.PROTECT,
        related_name='deals',
        verbose_name='agente responsável',
        null=True,
        blank=True,
    )
    producer = models.ForeignKey(
        'partners.Producer',
        on_delete=models.PROTECT,
        related_name='deals',
        verbose_name='produtor responsável',
        null=True,
        blank=True,
    )
    value = models.DecimalField(
        'valor estimado',
        max_digits=14,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(0)],
    )
    expected_close_date = models.DateField(
        'previsão de fechamento', null=True, blank=True
    )
    description = models.TextField('descrição', blank=True)
    ai_summary = models.TextField('resumo com IA', blank=True)
    created_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.PROTECT,
        related_name='created_deals',
        verbose_name='criado por',
    )

    objects = DealManager()

    class Meta:
        ordering = ('position', '-updated_at', '-pk')
        verbose_name = 'negociação'
        verbose_name_plural = 'negociações'
        constraints = [
            models.CheckConstraint(
                condition=Q(position__gte=0),
                name='deal_position_non_negative',
            ),
            models.CheckConstraint(
                condition=Q(value__gte=0),
                name='deal_value_non_negative',
            ),
        ]
        indexes = [
            models.Index(fields=('brokerage', 'stage', 'position')),
            models.Index(fields=('brokerage', 'expected_close_date')),
            models.Index(fields=('brokerage', 'value')),
            models.Index(fields=('created_by', 'updated_at')),
        ]

    def clean(self):
        """Validate tenant ownership and consistency of deal assignments."""
        super().clean()
        for field_name in (
            'client', 'stage', 'insurance_company', 'branch', 'agent',
            'producer', 'created_by',
        ):
            related = getattr(self, field_name, None)
            if (
                related is not None
                and self.brokerage_id is not None
                and related.brokerage_id != self.brokerage_id
            ):
                raise ValidationError({
                    field_name: _('Selecione um cadastro da sua corretora.')
                })
        if self.producer_id:
            producer_agent_id = self.producer.agent_id
            if producer_agent_id and not self.agent_id:
                self.agent = self.producer.agent
            elif producer_agent_id != self.agent_id:
                raise ValidationError({
                    'producer': _('O produtor deve pertencer ao agente selecionado.')
                })

    def save(self, *args, **kwargs):
        """Validate all deal relationships before persisting the record."""
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        """Return the deal title for relationship labels."""
        return self.title


class DealStageHistoryQuerySet(TenantQuerySet):
    """Limit history rows to transitions for deals visible to a user."""

    def for_user(self, user):
        """Return only transitions belonging to the user's visible deals."""
        queryset = super().for_user(user)
        if not getattr(user, 'is_authenticated', False):
            return queryset.none()
        return queryset.filter(
            deal__in=Deal.objects.for_user(user).values('pk')
        )


class DealStageHistoryManager(
    models.Manager.from_queryset(DealStageHistoryQuerySet)
):
    """Expose role-aware history visibility on the default manager."""

    def for_user(self, user):
        """Return stage history rows visible to the supplied user."""
        return self.get_queryset().for_user(user)


class DealStageHistory(TenantModel):
    """Audit a deal's movement between ordered stages in its pipeline."""

    deal = models.ForeignKey(
        Deal,
        on_delete=models.CASCADE,
        related_name='stage_history',
        verbose_name='negociação',
    )
    from_stage = models.ForeignKey(
        PipelineStage,
        on_delete=models.PROTECT,
        related_name='outgoing_deal_history',
        verbose_name='etapa anterior',
        null=True,
        blank=True,
    )
    to_stage = models.ForeignKey(
        PipelineStage,
        on_delete=models.PROTECT,
        related_name='incoming_deal_history',
        verbose_name='nova etapa',
    )
    moved_at = models.DateTimeField('movido em', default=timezone.now)

    objects = DealStageHistoryManager()

    class Meta:
        ordering = ('moved_at', 'pk')
        verbose_name = 'movimentação de negociação'
        verbose_name_plural = 'movimentações de negociações'
        indexes = [
            models.Index(
                fields=('brokerage', 'moved_at'),
                name='crm_history_tenant_move_idx',
            ),
            models.Index(
                fields=('deal', 'moved_at'),
                name='crm_history_deal_move_idx',
            ),
        ]

    def clean(self):
        """Require the deal and its stages to belong to one tenant pipeline."""
        super().clean()
        related_fields = ('deal', 'from_stage', 'to_stage')
        for field_name in related_fields:
            related = getattr(self, field_name, None)
            if (
                related is not None
                and self.brokerage_id is not None
                and related.brokerage_id != self.brokerage_id
            ):
                raise ValidationError({
                    field_name: _('Selecione um registro da sua corretora.')
                })
        if self.deal_id and self.to_stage_id:
            pipeline_id = self.deal.stage.pipeline_id
            if self.to_stage.pipeline_id != pipeline_id:
                raise ValidationError({
                    'to_stage': _('A etapa deve pertencer ao pipeline da negociação.')
                })
        if self.from_stage_id and self.to_stage_id:
            if self.from_stage.pipeline_id != self.to_stage.pipeline_id:
                raise ValidationError({
                    'from_stage': _('As etapas devem pertencer ao mesmo pipeline.')
                })

    def save(self, *args, **kwargs):
        """Validate tenant and pipeline ownership before recording movement."""
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        """Describe a deal's stage transition for audit and admin screens."""
        previous = self.from_stage.name if self.from_stage_id else 'Início'
        return f'{self.deal}: {previous} → {self.to_stage.name}'
