"""Tests for repeatable synthetic demonstration data."""

from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.models import Brokerage
from ai.models import ChatMessage, ChatSession
from base.models import Attachment, Notification
from claims.models import Claim
from commissions.models import Commission, CommissionSplit
from coverages.models import CoveredItem
from crm.models import Deal, DealStageHistory
from endorsements.models import Endorsement
from policies.models import Policy
from proposals.models import Proposal
from renewals.models import Renewal


class LoadFakeDataCommandTests(TestCase):
    """Verify the seed covers tenant workflows and is safe to repeat."""

    def test_load_is_multi_tenant_historical_and_idempotent(self):
        """Create two tenants with 24 months of linked demonstration records."""
        with TemporaryDirectory() as media_directory:
            with override_settings(MEDIA_ROOT=media_directory):
                call_command(
                    'load_fake_data',
                    brokerages=2,
                    months=24,
                    force=True,
                    stdout=StringIO(),
                )

                self.assertEqual(
                    Brokerage.objects.filter(
                        trade_name__startswith='Demonstração SCSI'
                    ).count(),
                    2,
                )
                self.assertEqual(Proposal.objects.count(), 48)
                self.assertEqual(Policy.objects.count(), 16)
                self.assertEqual(CoveredItem.objects.count(), 64)
                self.assertEqual(Claim.objects.count(), 8)
                self.assertEqual(Endorsement.objects.count(), 8)
                self.assertEqual(Renewal.objects.count(), 8)
                self.assertEqual(Commission.objects.count(), 16)
                self.assertEqual(CommissionSplit.objects.count(), 32)
                self.assertEqual(
                    set(Commission.objects.values_list('status', flat=True)),
                    {Commission.Status.PENDING, Commission.Status.PAID},
                )
                self.assertEqual(Deal.objects.count(), 24)
                self.assertEqual(DealStageHistory.objects.count(), 24)
                self.assertEqual(ChatSession.objects.count(), 6)
                self.assertEqual(ChatMessage.objects.count(), 12)
                self.assertEqual(Notification.objects.count(), 6)
                self.assertEqual(Attachment.objects.count(), 64)

                policy_dates = set(
                    Policy.objects.values_list('start_date', flat=True)
                )
                self.assertGreater(len(policy_dates), 1)
                self.assertLessEqual(max(policy_dates), timezone.localdate())
                proposal_dates = set(
                    Proposal.objects.values_list('created_at', flat=True)
                )
                self.assertEqual(len(proposal_dates), 24)
                oldest_proposal = min(proposal_dates).date()
                today = timezone.localdate()
                age_in_months = (
                    (today.year - oldest_proposal.year) * 12
                    + today.month
                    - oldest_proposal.month
                )
                self.assertGreaterEqual(age_in_months, 23)

                for attachment in Attachment.objects.all():
                    self.assertTrue(
                        Path(media_directory, attachment.file.name).is_file()
                    )

                first_run_counts = {
                    model: model.objects.count()
                    for model in (
                        Brokerage,
                        Proposal,
                        Policy,
                        CoveredItem,
                        Claim,
                        Endorsement,
                        Renewal,
                        Commission,
                        CommissionSplit,
                        Deal,
                        DealStageHistory,
                        ChatSession,
                        ChatMessage,
                        Notification,
                        Attachment,
                    )
                }
                call_command(
                    'load_fake_data',
                    brokerages=2,
                    months=24,
                    force=True,
                    stdout=StringIO(),
                )
                for model, first_count in first_run_counts.items():
                    self.assertEqual(model.objects.count(), first_count)
