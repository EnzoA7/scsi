"""CRM permission helpers shared by the application and admin."""


def can_manage_deal(user, deal):
    """Return whether a brokerage user may edit the supplied deal."""
    if not getattr(user, 'is_authenticated', False):
        return False
    if not user.brokerage_id or user.brokerage_id != deal.brokerage_id:
        return False
    if user.role == 'owner':
        return True
    return (
        deal.created_by_id == user.pk
        or (deal.agent_id and deal.agent.user_id == user.pk)
        or (deal.producer_id and deal.producer.user_id == user.pk)
        or (
            deal.producer_id
            and deal.producer.agent_id
            and deal.producer.agent.user_id == user.pk
        )
    )
