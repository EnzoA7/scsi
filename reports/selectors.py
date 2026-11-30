"""Reusable tenant, role, dimension, and period filters for analytics."""


DIMENSION_PATHS = {
    'insurer': 'insurance_company_id',
    'branch': 'branch_id',
    'agent': 'agent_id',
    'producer': 'producer_id',
}


def visible_queryset(model, user):
    """Return the model's role-aware records for a brokerage user."""
    if not getattr(user, 'brokerage_id', None):
        return model.objects.none()
    return model.objects.for_user(user)


def apply_dimensions(queryset, filters, prefix=''):
    """Apply common relationship filters without accepting raw foreign keys."""
    for key, path in DIMENSION_PATHS.items():
        selected = filters.get(key)
        selected_id = getattr(selected, 'pk', selected)
        if selected_id:
            queryset = queryset.filter(**{f'{prefix}{path}': selected_id})
    return queryset


def apply_period(queryset, filters, field):
    """Filter a date or date-truncated datetime field by an inclusive period."""
    date_from = filters.get('date_from')
    date_to = filters.get('date_to')
    if date_from:
        queryset = queryset.filter(**{f'{field}__gte': date_from})
    if date_to:
        queryset = queryset.filter(**{f'{field}__lte': date_to})
    return queryset


def apply_status(queryset, filters, choices, field='status'):
    """Apply a status only when it is valid for the selected report records."""
    status = filters.get('status')
    if not status:
        return queryset
    valid_values = {value for value, _ in choices}
    if status not in valid_values:
        return queryset.none()
    return queryset.filter(**{field: status})

