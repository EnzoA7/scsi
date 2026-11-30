"""Tenant- and role-scoped CRM pipeline and deal views."""

from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Max, Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views import View
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    TemplateView,
    UpdateView,
)

from accounts.models import Brokerage
from insurers.models import Branch, InsuranceCompany
from partners.models import Agent, Producer
from proposals.models import Proposal

from .forms import DealForm, PipelineForm, PipelineStageForm
from .models import Deal, DealStageHistory, Pipeline, PipelineStage
from .permissions import can_manage_deal
from .services import create_default_stages, ensure_default_pipeline


def _tenant_queryset(model, user):
    """Return a model queryset constrained to a brokerage-bound user."""
    if not user.brokerage_id:
        return model.objects.none()
    return model.objects.for_user(user)


def _deal_queryset(user):
    """Return the role-visible deals without platform-wide superuser access."""
    return _tenant_queryset(Deal, user).select_related(
        'client',
        'stage__pipeline',
        'insurance_company',
        'branch',
        'agent',
        'producer__agent',
        'created_by',
    )


def _tenant_pipelines(user):
    """Return pipelines belonging to the signed-in user's brokerage only."""
    return Pipeline.objects.filter(brokerage_id=user.brokerage_id).order_by(
        '-is_default', 'name', 'pk'
    ) if user.brokerage_id else Pipeline.objects.none()


def _compact_stage_order(pipeline_id):
    """Normalize stage order numbers after a reorder or deletion."""
    stages = list(
        PipelineStage.objects.filter(pipeline_id=pipeline_id)
        .select_for_update()
        .order_by('order', 'pk')
    )
    reordered_at = timezone.now()
    for position, stage in enumerate(stages):
        if stage.order != position:
            PipelineStage.objects.filter(pk=stage.pk).update(
                order=position, updated_at=reordered_at
            )


def _compact_deal_positions(brokerage_id, stage_id):
    """Normalize kanban positions within one tenant stage."""
    deals = list(
        Deal.objects.filter(
            brokerage_id=brokerage_id,
            stage_id=stage_id,
        ).select_for_update().order_by('position', 'pk')
    )
    reordered_at = timezone.now()
    for position, deal in enumerate(deals):
        if deal.position != position:
            Deal.objects.filter(pk=deal.pk).update(
                position=position, updated_at=reordered_at
            )


def _parse_decimal(value):
    """Return a finite non-negative decimal filter or ``None``."""
    if not value:
        return None
    try:
        parsed = Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        return None
    if not parsed.is_finite() or parsed < 0:
        return None
    return parsed


class OwnerRequiredMixin(UserPassesTestMixin):
    """Allow pipeline configuration only to brokerage owners."""

    def test_func(self):
        """Require an owner account bound to a brokerage."""
        return bool(self.request.user.brokerage_id) and (
            self.request.user.role == 'owner'
        )


class PipelineListView(LoginRequiredMixin, OwnerRequiredMixin, ListView):
    """Show pipelines and their ordered stages for owner customization."""

    model = Pipeline
    template_name = 'crm/pipeline_list.html'
    context_object_name = 'pipelines'

    def get_queryset(self):
        """Restrict pipeline configuration to the current brokerage."""
        return _tenant_pipelines(self.request.user).prefetch_related('stages')


class PipelineFormMixin:
    """Bind created and edited pipelines to the signed-in brokerage."""

    model = Pipeline
    form_class = PipelineForm
    template_name = 'crm/pipeline_form.html'

    def get_queryset(self):
        """Prevent changes to pipelines owned by another brokerage."""
        return _tenant_pipelines(self.request.user)

    def form_valid(self, form):
        """Save a pipeline and seed its stages when it is first created."""
        if not self.request.user.brokerage_id:
            raise PermissionDenied
        form.instance.brokerage = self.request.user.brokerage
        is_new = form.instance.pk is None
        with transaction.atomic():
            Brokerage.objects.select_for_update().get(
                pk=self.request.user.brokerage_id
            )
            if is_new and not _tenant_pipelines(self.request.user).filter(
                is_default=True
            ).exists():
                form.instance.is_default = True
            response = super().form_valid(form)
            if is_new:
                create_default_stages(self.object)
        messages.success(self.request, 'Pipeline salvo com sucesso.')
        return response

    def get_success_url(self):
        """Return the pipeline configuration page."""
        return reverse('crm:pipelines')


class PipelineCreateView(
    LoginRequiredMixin, OwnerRequiredMixin, PipelineFormMixin, CreateView
):
    """Create a pipeline under the owner's brokerage."""


class PipelineUpdateView(
    LoginRequiredMixin, OwnerRequiredMixin, PipelineFormMixin, UpdateView
):
    """Update a pipeline under the owner's brokerage."""


class PipelineDeleteView(
    LoginRequiredMixin, OwnerRequiredMixin, DeleteView
):
    """Delete an unused, non-default pipeline safely."""

    model = Pipeline
    template_name = 'crm/pipeline_confirm_delete.html'
    success_url = reverse_lazy('crm:pipelines')

    def get_queryset(self):
        """Protect the default pipeline and scope deletion to its tenant."""
        return _tenant_pipelines(self.request.user).filter(is_default=False)

    def post(self, request, *args, **kwargs):
        """Keep pipelines containing deals and report the protection."""
        self.object = self.get_object()
        from django.db.models import ProtectedError

        with transaction.atomic():
            Pipeline.objects.select_for_update().get(
                pk=self.object.pk,
                brokerage_id=request.user.brokerage_id,
            )
            try:
                with transaction.atomic():
                    return super().post(request, *args, **kwargs)
            except ProtectedError:
                messages.error(
                    request,
                    'Este pipeline contém negócios e não pode ser excluído.',
                )
                return redirect('crm:pipelines')

    def form_valid(self, form):
        """Report successful removal of an unused pipeline."""
        response = super().form_valid(form)
        messages.success(self.request, 'Pipeline excluído com sucesso.')
        return response


class PipelineSetDefaultView(
    LoginRequiredMixin, OwnerRequiredMixin, View
):
    """Set one of the brokerage pipelines as its default funnel."""

    def post(self, request, *args, **kwargs):
        """Switch the default pipeline atomically within the tenant."""
        with transaction.atomic():
            Brokerage.objects.select_for_update().get(
                pk=request.user.brokerage_id
            )
            pipeline = get_object_or_404(
                _tenant_pipelines(request.user).select_for_update(),
                pk=kwargs['pk'],
            )
            Pipeline.objects.filter(
                brokerage_id=request.user.brokerage_id
            ).update(is_default=False)
            pipeline.is_default = True
            pipeline.save(update_fields=('is_default', 'updated_at'))
        messages.success(request, 'Pipeline padrão atualizado.')
        return redirect('crm:pipelines')


class PipelineStageFormMixin:
    """Bind stage forms to one tenant pipeline and preserve custom ordering."""

    model = PipelineStage
    form_class = PipelineStageForm
    template_name = 'crm/stage_form.html'

    def get_pipeline(self):
        """Resolve the pipeline from the URL within the current brokerage."""
        if getattr(self, 'object', None) is not None:
            return self.object.pipeline
        return get_object_or_404(
            _tenant_pipelines(self.request.user),
            pk=self.kwargs['pipeline_pk'],
        )

    def get_form_kwargs(self):
        """Pass the scoped pipeline required by the stage form."""
        kwargs = super().get_form_kwargs()
        kwargs['pipeline'] = self.get_pipeline()
        return kwargs

    def get_queryset(self):
        """Limit stage changes to this user's brokerage."""
        return PipelineStage.objects.filter(
            brokerage_id=self.request.user.brokerage_id
        ).select_related('pipeline')

    def form_valid(self, form):
        """Save stage order and ownership for the resolved pipeline."""
        pipeline = self.get_pipeline()
        form.instance.pipeline = pipeline
        form.instance.brokerage = self.request.user.brokerage
        requested_order = form.cleaned_data['order']
        with transaction.atomic():
            Pipeline.objects.select_for_update().get(
                pk=pipeline.pk,
                brokerage_id=self.request.user.brokerage_id,
            )
            response = super().form_valid(form)
            stages = list(
                PipelineStage.objects.filter(pipeline=pipeline)
                .select_for_update()
                .exclude(pk=self.object.pk)
                .order_by('order', 'pk')
            )
            insertion_order = min(max(requested_order, 0), len(stages))
            stages.insert(insertion_order, self.object)
            for position, stage in enumerate(stages):
                if stage.order != position:
                    PipelineStage.objects.filter(pk=stage.pk).update(
                        order=position, updated_at=timezone.now()
                    )
                    stage.order = position
        messages.success(self.request, 'Etapa salva com sucesso.')
        return response

    def get_success_url(self):
        """Return to the pipeline and stage settings."""
        return reverse('crm:pipelines')

    def get_context_data(self, **kwargs):
        """Expose the pipeline name to the shared stage form template."""
        context = super().get_context_data(**kwargs)
        context['pipeline'] = self.get_pipeline()
        return context


class PipelineStageCreateView(
    LoginRequiredMixin,
    OwnerRequiredMixin,
    PipelineStageFormMixin,
    CreateView,
):
    """Add a stage to a brokerage pipeline."""

    def get_initial(self):
        """Place new stages after the current final stage by default."""
        initial = super().get_initial()
        pipeline = self.get_pipeline()
        initial['order'] = (
            pipeline.stages.aggregate(max_order=Max('order'))['max_order'] or 0
        ) + (1 if pipeline.stages.exists() else 0)
        return initial


class PipelineStageUpdateView(
    LoginRequiredMixin,
    OwnerRequiredMixin,
    PipelineStageFormMixin,
    UpdateView,
):
    """Update a stage's label, color, order, and outcome."""

    def get_pipeline(self):
        """Resolve the existing stage's pipeline within the tenant."""
        if not hasattr(self, 'object') or self.object is None:
            self.object = self.get_object()
        return self.object.pipeline


class PipelineStageDeleteView(
    LoginRequiredMixin, OwnerRequiredMixin, DeleteView
):
    """Delete a stage only when no deal depends on it."""

    model = PipelineStage
    template_name = 'crm/stage_confirm_delete.html'

    def get_queryset(self):
        """Scope stage deletion to the signed-in brokerage."""
        return PipelineStage.objects.filter(
            brokerage_id=self.request.user.brokerage_id
        ).select_related('pipeline')

    def get_success_url(self):
        """Return to pipeline and stage settings."""
        return reverse('crm:pipelines')

    def post(self, request, *args, **kwargs):
        """Preserve stages referenced by deals and explain the failure."""
        self.object = self.get_object()
        if self.object.pipeline.stages.count() <= 1:
            messages.error(request, 'O pipeline precisa manter ao menos uma etapa.')
            return redirect('crm:pipelines')
        from django.db.models import ProtectedError

        with transaction.atomic():
            Pipeline.objects.select_for_update().get(
                pk=self.object.pipeline_id,
                brokerage_id=request.user.brokerage_id,
            )
            PipelineStage.objects.select_for_update().get(pk=self.object.pk)
            if self.object.pipeline.stages.count() <= 1:
                messages.error(
                    request,
                    'O pipeline precisa manter ao menos uma etapa.',
                )
                return redirect('crm:pipelines')
            try:
                with transaction.atomic():
                    return super().post(request, *args, **kwargs)
            except ProtectedError:
                messages.error(
                    request,
                    'Esta etapa contém negócios. Mova-os antes de excluí-la.',
                )
                return redirect('crm:pipelines')

    def form_valid(self, form):
        """Report successful stage removal."""
        pipeline_id = self.object.pipeline_id
        with transaction.atomic():
            response = super().form_valid(form)
            _compact_stage_order(pipeline_id)
        messages.success(self.request, 'Etapa excluída com sucesso.')
        return response


class KanbanView(LoginRequiredMixin, TemplateView):
    """Render a role-scoped board with one column for each pipeline stage."""

    template_name = 'crm/kanban.html'

    def get_pipeline(self):
        """Resolve the requested pipeline or the brokerage default."""
        user = self.request.user
        if not user.brokerage_id:
            raise PermissionDenied
        selected = self.request.GET.get('pipeline', '')
        if selected:
            return get_object_or_404(_tenant_pipelines(user), pk=selected)
        return ensure_default_pipeline(user.brokerage)

    def get_context_data(self, **kwargs):
        """Build ordered stage columns and deal editing capabilities."""
        context = super().get_context_data(**kwargs)
        pipeline = self.get_pipeline()
        stages = list(
            pipeline.stages.filter(brokerage_id=self.request.user.brokerage_id)
            .order_by('order', 'pk')
        )
        deals = _deal_queryset(self.request.user).filter(
            stage__pipeline=pipeline
        ).order_by('stage__order', 'stage_id', 'position', 'pk')
        deals_by_stage = {stage.pk: [] for stage in stages}
        for deal in deals:
            deals_by_stage.setdefault(deal.stage_id, []).append(deal)

        columns = []
        for stage in stages:
            stage_deals = deals_by_stage[stage.pk]
            columns.append({
                'stage': stage,
                'deals': [
                    {'deal': deal, 'can_edit': can_manage_deal(
                        self.request.user, deal
                    )}
                    for deal in stage_deals
                ],
                'count': len(stage_deals),
                'total': sum(
                    (deal.value for deal in stage_deals), Decimal('0.00')
                ),
            })
        context.update({
            'pipeline': pipeline,
            'pipelines': _tenant_pipelines(self.request.user),
            'columns': columns,
            'stages': stages,
            'can_manage_pipelines': self.request.user.role == 'owner',
            'can_create': bool(self.request.user.brokerage_id),
        })
        return context


class DealListView(LoginRequiredMixin, ListView):
    """Search and filter deals as a paginated CRM grid."""

    model = Deal
    template_name = 'crm/deal_list.html'
    context_object_name = 'deals'
    paginate_by = 25

    def get_queryset(self):
        """Apply tenant, role, responsibility, date, and value filters."""
        queryset = _deal_queryset(self.request.user).order_by(
            'expected_close_date', '-updated_at', '-pk'
        )
        query = self.request.GET.get('q', '').strip()
        pipeline_id = self.request.GET.get('pipeline', '')
        stage_id = self.request.GET.get('stage', '')
        responsible = self.request.GET.get('responsible', '')
        date_from = parse_date(self.request.GET.get('date_from', ''))
        date_to = parse_date(self.request.GET.get('date_to', ''))
        value_min = _parse_decimal(self.request.GET.get('value_min', ''))
        value_max = _parse_decimal(self.request.GET.get('value_max', ''))
        if query:
            queryset = queryset.filter(
                Q(title__icontains=query)
                | Q(client__name__icontains=query)
                | Q(insurance_company__name__icontains=query)
                | Q(branch__name__icontains=query)
                | Q(agent__name__icontains=query)
                | Q(producer__name__icontains=query)
            )
        if pipeline_id.isdigit() and _tenant_pipelines(
            self.request.user
        ).filter(pk=pipeline_id).exists():
            queryset = queryset.filter(stage__pipeline_id=pipeline_id)
        if stage_id.isdigit() and PipelineStage.objects.filter(
            brokerage_id=self.request.user.brokerage_id,
            pk=stage_id,
        ).exists():
            queryset = queryset.filter(stage_id=stage_id)
        if responsible.startswith('agent:') and responsible[6:].isdigit():
            queryset = queryset.filter(agent_id=responsible[6:])
        elif responsible.startswith('producer:') and responsible[9:].isdigit():
            queryset = queryset.filter(producer_id=responsible[9:])
        if date_from:
            queryset = queryset.filter(expected_close_date__gte=date_from)
        if date_to:
            queryset = queryset.filter(expected_close_date__lte=date_to)
        if value_min is not None:
            queryset = queryset.filter(value__gte=value_min)
        if value_max is not None:
            queryset = queryset.filter(value__lte=value_max)
        return queryset

    def get_context_data(self, **kwargs):
        """Provide scoped filter choices and the current filter query string."""
        context = super().get_context_data(**kwargs)
        params = self.request.GET.copy()
        params.pop('page', None)
        visible_page = context.get('page_obj')
        displayed_deals = (
            visible_page.object_list if visible_page else context['deals']
        )
        context['deal_rows'] = [
            {
                'deal': deal,
                'can_edit': can_manage_deal(self.request.user, deal),
            }
            for deal in displayed_deals
        ]
        context.update({
            'query': self.request.GET.get('q', '').strip(),
            'selected_pipeline': self.request.GET.get('pipeline', ''),
            'selected_stage': self.request.GET.get('stage', ''),
            'selected_responsible': self.request.GET.get('responsible', ''),
            'date_from': self.request.GET.get('date_from', ''),
            'date_to': self.request.GET.get('date_to', ''),
            'value_min': self.request.GET.get('value_min', ''),
            'value_max': self.request.GET.get('value_max', ''),
            'pipelines': _tenant_pipelines(self.request.user),
            'stages': PipelineStage.objects.filter(
                brokerage_id=self.request.user.brokerage_id
            ).select_related('pipeline').order_by('pipeline__name', 'order', 'pk'),
            'agents': Agent.objects.for_user(self.request.user).order_by('name'),
            'producers': Producer.objects.for_user(
                self.request.user
            ).order_by('name'),
            'responsible_choices': [
                (f'agent:{agent.pk}', f'Agente · {agent.name}')
                for agent in Agent.objects.for_user(
                    self.request.user
                ).order_by('name')
            ] + [
                (f'producer:{producer.pk}', f'Produtor · {producer.name}')
                for producer in Producer.objects.for_user(
                    self.request.user
                ).order_by('name')
            ],
            'can_create': bool(self.request.user.brokerage_id),
            'filter_query': params.urlencode(),
            'can_manage_pipelines': self.request.user.role == 'owner',
        })
        return context


class DealFormMixin:
    """Share tenant binding and form choices across deal create and edit."""

    model = Deal
    form_class = DealForm
    template_name = 'crm/deal_form.html'

    def get_pipeline(self):
        """Resolve the selected pipeline or the deal's current pipeline."""
        if getattr(self, 'object', None) is not None:
            return self.object.stage.pipeline
        user = self.request.user
        if not user.brokerage_id:
            raise PermissionDenied
        pipeline_id = self.request.GET.get('pipeline') or self.request.POST.get(
            'pipeline'
        )
        if pipeline_id:
            return get_object_or_404(_tenant_pipelines(user), pk=pipeline_id)
        return ensure_default_pipeline(user.brokerage)

    def get_form_kwargs(self):
        """Pass the current user and pipeline to the model form."""
        kwargs = super().get_form_kwargs()
        kwargs.update({'user': self.request.user, 'pipeline': self.get_pipeline()})
        return kwargs

    def form_valid(self, form):
        """Save the deal in the current tenant and initialize its position."""
        if not self.request.user.brokerage_id:
            raise PermissionDenied
        form.instance.brokerage = self.request.user.brokerage
        is_new = not form.instance.pk
        old_stage_id = form.instance.stage_id if not is_new else None
        stage_changed = old_stage_id and old_stage_id != form.instance.stage_id
        if is_new:
            form.instance.created_by = self.request.user
            with transaction.atomic():
                PipelineStage.objects.select_for_update().get(
                    pk=form.instance.stage_id,
                    brokerage_id=self.request.user.brokerage_id,
                )
                last_position = Deal.objects.filter(
                    brokerage_id=self.request.user.brokerage_id,
                    stage=form.instance.stage,
                ).aggregate(max_position=Max('position'))['max_position']
                form.instance.position = (
                    last_position + 1 if last_position is not None else 0
                )
                response = super().form_valid(form)
        elif stage_changed:
            with transaction.atomic():
                locked_stage_ids = sorted({
                    old_stage_id,
                    form.instance.stage_id,
                })
                list(
                    PipelineStage.objects.filter(
                        brokerage_id=self.request.user.brokerage_id,
                        pk__in=locked_stage_ids,
                    ).select_for_update().order_by('pk')
                )
                last_position = Deal.objects.filter(
                    brokerage_id=self.request.user.brokerage_id,
                    stage=form.instance.stage,
                ).aggregate(max_position=Max('position'))['max_position']
                form.instance.position = (
                    last_position + 1 if last_position is not None else 0
                )
                response = super().form_valid(form)
                _compact_deal_positions(
                    self.request.user.brokerage_id, old_stage_id
                )
        else:
            response = super().form_valid(form)
        messages.success(self.request, 'Negociação salva com sucesso.')
        return response

    def get_success_url(self):
        """Show the saved deal's details."""
        return reverse('crm:deal_detail', kwargs={'pk': self.object.pk})


class DealCreateView(LoginRequiredMixin, DealFormMixin, CreateView):
    """Create a sales deal in the brokerage's selected pipeline."""

    def get_initial(self):
        """Preselect the first stage in the chosen pipeline."""
        initial = super().get_initial()
        first_stage = self.get_pipeline().stages.order_by('order', 'pk').first()
        if first_stage:
            initial['stage'] = first_stage.pk
        return initial


class DealUpdateView(LoginRequiredMixin, DealFormMixin, UpdateView):
    """Update a deal visible and editable by the signed-in user."""

    def get_queryset(self):
        """Limit edits to records visible to the current commercial role."""
        return _deal_queryset(self.request.user)

    def dispatch(self, request, *args, **kwargs):
        """Reject updates to visible deals outside the user's edit rights."""
        if not request.user.is_authenticated:
            return super().dispatch(request, *args, **kwargs)
        self.object = self.get_object()
        if not can_manage_deal(request.user, self.object):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)


class DealDetailView(LoginRequiredMixin, DetailView):
    """Show a role-visible deal and available proposal conversions."""

    model = Deal
    template_name = 'crm/deal_detail.html'
    context_object_name = 'deal'

    def get_queryset(self):
        """Load only deals visible to the signed-in user."""
        return _deal_queryset(self.request.user)

    def get_context_data(self, **kwargs):
        """Expose edit rights and tenant-visible proposals for this deal."""
        context = super().get_context_data(**kwargs)
        proposals = Proposal.objects.for_user(self.request.user).filter(
            deal=self.object
        ).order_by('-created_at', '-pk')
        context.update({
            'can_edit': can_manage_deal(self.request.user, self.object),
            'proposals': proposals,
            'can_convert': (
                can_manage_deal(self.request.user, self.object)
                and self.object.client_id
                and self.object.insurance_company_id
                and self.object.branch_id
                and not proposals.exists()
            ),
        })
        return context


class DealDeleteView(LoginRequiredMixin, DeleteView):
    """Delete an editable deal only when no proposal protects it."""

    model = Deal
    template_name = 'crm/deal_confirm_delete.html'
    success_url = reverse_lazy('crm:grid')

    def get_queryset(self):
        """Limit deletions to deals visible to the signed-in user."""
        return _deal_queryset(self.request.user)

    def dispatch(self, request, *args, **kwargs):
        """Allow deletion only to the owner or assigned deal manager."""
        if not request.user.is_authenticated:
            return super().dispatch(request, *args, **kwargs)
        self.object = self.get_object()
        if not can_manage_deal(request.user, self.object):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Preserve deals already converted into proposals."""
        self.object = self.get_object()
        from django.db.models import ProtectedError

        try:
            return super().post(request, *args, **kwargs)
        except ProtectedError:
            messages.error(
                request,
                'Esta negociação possui proposta vinculada e não pode ser excluída.',
            )
            return redirect('crm:deal_detail', pk=self.object.pk)

    def form_valid(self, form):
        """Report successful deal removal."""
        response = super().form_valid(form)
        messages.success(self.request, 'Negociação excluída com sucesso.')
        return response


class DealMoveView(LoginRequiredMixin, View):
    """Persist an authorized card move between stages or positions."""

    def post(self, request, *args, **kwargs):
        """Move one deal within its pipeline without exposing hidden records."""
        if not request.user.brokerage_id:
            return JsonResponse({'error': 'Negociação não encontrada.'}, status=404)
        with transaction.atomic():
            candidate = get_object_or_404(
                Deal.objects.filter(
                    brokerage_id=request.user.brokerage_id
                ),
                pk=kwargs['pk'],
            )
            if not can_manage_deal(request.user, candidate):
                raise Http404
            try:
                target_stage_id = int(request.POST.get('stage', ''))
                requested_position = max(0, int(request.POST.get('position', '0')))
            except (TypeError, ValueError):
                return JsonResponse(
                    {'error': 'Informe uma etapa e uma posição válidas.'},
                    status=400,
                )

            initial_stage_id = candidate.stage_id
            stage_ids = sorted({initial_stage_id, target_stage_id})
            stages = list(
                PipelineStage.objects.filter(
                    brokerage_id=request.user.brokerage_id,
                    pk__in=stage_ids,
                ).select_for_update().order_by('pk')
            )
            stage_by_id = {stage.pk: stage for stage in stages}
            source_stage = stage_by_id.get(initial_stage_id)
            target_stage = stage_by_id.get(target_stage_id)
            if target_stage is None:
                return JsonResponse(
                    {'error': 'Etapa não encontrada.'}, status=404
                )
            if source_stage is None:
                return JsonResponse(
                    {'error': 'Etapa não encontrada.'}, status=404
                )
            if target_stage.pipeline_id != source_stage.pipeline_id:
                return JsonResponse(
                    {'error': 'A etapa não pertence ao pipeline da negociação.'},
                    status=400,
                )

            deal = get_object_or_404(
                Deal.objects.filter(
                    brokerage_id=request.user.brokerage_id
                ).select_for_update(),
                pk=kwargs['pk'],
            )
            if deal.stage_id != initial_stage_id:
                return JsonResponse(
                    {
                        'error': (
                            'A negociação foi movida por outra ação. '
                            'Atualize o kanban.'
                        )
                    },
                    status=409,
                )
            if not can_manage_deal(request.user, deal):
                raise Http404

            source_stage_id = deal.stage_id
            source = list(
                Deal.objects.filter(
                    brokerage_id=request.user.brokerage_id,
                    stage_id=source_stage_id,
                ).select_for_update().order_by('position', 'pk')
            )
            source = [item for item in source if item.pk != deal.pk]
            if source_stage_id == target_stage_id:
                destination = source
            else:
                destination = list(
                    Deal.objects.filter(
                        brokerage_id=request.user.brokerage_id,
                        stage_id=target_stage_id,
                    ).select_for_update().order_by('position', 'pk')
                )

            visible_destination_ids = set(
                _deal_queryset(request.user)
                .filter(stage_id=target_stage_id)
                .values_list('pk', flat=True)
            )
            visible_destination = [
                item for item in destination
                if item.pk in visible_destination_ids and item.pk != deal.pk
            ]
            if requested_position < len(visible_destination):
                before_id = visible_destination[requested_position].pk
                insertion_index = next(
                    index for index, item in enumerate(destination)
                    if item.pk == before_id
                )
            else:
                insertion_index = len(destination)
            destination.insert(insertion_index, deal)
            deal.stage = target_stage

            moved_at = timezone.now()
            if source_stage_id != target_stage_id:
                for position, item in enumerate(source):
                    item.position = position
                    item.updated_at = moved_at
                Deal.objects.bulk_update(source, ('position', 'updated_at'))
            for position, item in enumerate(destination):
                item.position = position
                item.updated_at = moved_at
            Deal.objects.bulk_update(
                destination, ('stage', 'position', 'updated_at')
            )
            if source_stage_id != target_stage_id:
                DealStageHistory.objects.create(
                    brokerage_id=deal.brokerage_id,
                    deal=deal,
                    from_stage_id=source_stage_id,
                    to_stage_id=target_stage_id,
                )

            visible_counts = {
                stage_id: _deal_queryset(request.user)
                .filter(stage_id=stage_id).count()
                for stage_id in {source_stage_id, target_stage_id}
            }

        return JsonResponse({
            'deal_id': deal.pk,
            'stage_id': target_stage_id,
            'source_stage_id': source_stage_id,
            'position': deal.position,
            'counts': visible_counts,
        })


class DealConvertToProposalView(LoginRequiredMixin, View):
    """Create a draft proposal from a fully qualified CRM deal."""

    def post(self, request, *args, **kwargs):
        """Convert a deal atomically while avoiding duplicate submissions."""
        with transaction.atomic():
            deal = get_object_or_404(
                Deal.objects.filter(
                    brokerage_id=request.user.brokerage_id
                ).select_for_update(),
                pk=kwargs['pk'],
            )
            if not can_manage_deal(request.user, deal):
                raise Http404
            if not all((
                deal.client_id,
                deal.insurance_company_id,
                deal.branch_id,
            )):
                messages.error(
                    request,
                    'Informe cliente, seguradora e ramo antes de criar a proposta.',
                )
                return redirect('crm:deal_detail', pk=deal.pk)
            existing = Proposal.objects.for_user(request.user).filter(
                deal=deal
            ).order_by('created_at', 'pk').first()
            if existing:
                return redirect('proposals:detail', pk=existing.pk)

            proposal = Proposal.objects.create(
                brokerage=deal.brokerage,
                deal=deal,
                client=deal.client,
                insurance_company=deal.insurance_company,
                branch=deal.branch,
                agent=deal.agent,
                producer=deal.producer,
                status=Proposal.Status.DRAFT,
                base_premium=deal.value,
                commission_rate=Decimal('0.00'),
                notes=deal.description,
                created_by=request.user,
            )
        messages.success(
            request,
            'Proposta criada a partir da negociação. Revise os dados e complete a cotação.',
        )
        return redirect('proposals:detail', pk=proposal.pk)
