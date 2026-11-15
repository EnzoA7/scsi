"""Small domain services shared by CRM views and brokerage onboarding."""

from django.db import IntegrityError, transaction

from accounts.models import Brokerage

from .models import Pipeline, PipelineStage


DEFAULT_STAGES = (
    ('Novo', '#3454D1', False, False),
    ('Qualificação', '#17A2B8', False, False),
    ('Cotação', '#FFC107', False, False),
    ('Proposta enviada', '#6F42C1', False, False),
    ('Fechado', '#28A745', True, False),
    ('Perdido', '#DC3545', False, True),
)


def create_default_stages(pipeline):
    """Create the standard sales funnel stages for a new pipeline."""
    PipelineStage.objects.bulk_create([
        PipelineStage(
            brokerage_id=pipeline.brokerage_id,
            pipeline=pipeline,
            name=name,
            color=color,
            order=index,
            is_won=is_won,
            is_lost=is_lost,
        )
        for index, (name, color, is_won, is_lost) in enumerate(DEFAULT_STAGES)
    ])


def ensure_default_pipeline(brokerage):
    """Return the brokerage's default pipeline, creating it when absent."""
    with transaction.atomic():
        Brokerage.objects.select_for_update().get(pk=brokerage.pk)
        pipeline = Pipeline.objects.filter(
            brokerage=brokerage, is_default=True
        ).first()
        if pipeline is None:
            try:
                with transaction.atomic():
                    pipeline = Pipeline.objects.create(
                        brokerage=brokerage,
                        name='Pipeline de vendas',
                        is_default=True,
                    )
            except IntegrityError:
                pipeline = Pipeline.objects.get(
                    brokerage=brokerage, is_default=True
                )
        if not pipeline.stages.exists():
            create_default_stages(pipeline)
        return pipeline
