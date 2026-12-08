"""Demo provisioning regression checks."""
import os
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from violations.models import AlertNotification, VehicleRecord, VerifiedViolation, ViolationIncident


class DemoSeedTests(TestCase):
    def test_seed_creates_role_logins_and_repeatable_workflow_data(self):
        passwords = {
            "ROADGUARD_DEMO_ADMIN_PASSWORD": "Training-Sample-Admin-714!",
            "ROADGUARD_DEMO_OFFICER_PASSWORD": "Training-Sample-Officer-529!",
        }
        with patch.dict(os.environ, passwords):
            call_command("seed_demo", stdout=StringIO())
            call_command("seed_demo", stdout=StringIO())

        self.assertEqual(User.objects.count(), 2)
        self.assertEqual(VehicleRecord.objects.count(), 1)
        self.assertCountEqual(
            ViolationIncident.objects.values_list("status", flat=True),
            [ViolationIncident.Status.PENDING, ViolationIncident.Status.APPROVED, ViolationIncident.Status.REJECTED],
        )
        self.assertEqual(VerifiedViolation.objects.count(), 1)
        self.assertEqual(AlertNotification.objects.count(), 5)

        self.assertTrue(self.client.login(username="demo_admin", password=passwords["ROADGUARD_DEMO_ADMIN_PASSWORD"]))
        self.assertFalse(User.objects.get(username="demo_admin").is_superuser)
        self.assertEqual(self.client.get(reverse("violations:review_queue")).status_code, 200)
        self.client.logout()

        self.assertTrue(self.client.login(username="demo_officer", password=passwords["ROADGUARD_DEMO_OFFICER_PASSWORD"]))
        self.assertEqual(self.client.get(reverse("violations:review_queue")).status_code, 403)
        self.assertEqual(self.client.get(reverse("violations:alert_list")).status_code, 200)

    def test_seed_requires_two_passwords(self):
        missing_passwords = {"ROADGUARD_DEMO_ADMIN_PASSWORD": "", "ROADGUARD_DEMO_OFFICER_PASSWORD": ""}
        with patch.dict(os.environ, missing_passwords):
            with self.assertRaisesMessage(CommandError, "Set both"):
                call_command("seed_demo", stdout=StringIO())
        self.assertEqual(User.objects.count(), 0)
