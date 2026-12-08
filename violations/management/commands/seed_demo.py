"""Prepare dedicated demonstration users and synthetic incidents."""
import os
from datetime import timedelta

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from violations.forms import IncidentForm
from violations.models import VehicleRecord, ViolationIncident
from violations.services import decide_incident, save_new_incident


DEMO_SCENARIOS = (
    (
        ViolationIncident.ViolationType.OVERSPEEDING,
        "Colon Street, Cebu City",
        "Demo scenario 1. Simulated speed indicator awaiting review.",
        ViolationIncident.Status.PENDING,
        True,
    ),
    (
        ViolationIncident.ViolationType.RED_LIGHT,
        "Osmeña Boulevard, Cebu City",
        "Demo scenario 2. Fictional observation of a red-light crossing.",
        ViolationIncident.Status.APPROVED,
        False,
    ),
    (
        ViolationIncident.ViolationType.RECKLESS,
        "N. Bacalso Avenue, Cebu City",
        "Demo scenario 3. Fictional observation with inconclusive details.",
        ViolationIncident.Status.REJECTED,
        False,
    ),
)


class Command(BaseCommand):
    help = "Seed demo users and fictional traffic incidents in a dedicated demonstration database."

    @transaction.atomic
    def handle(self, *args, **options):
        admin_password = os.environ.get("ROADGUARD_DEMO_ADMIN_PASSWORD")
        officer_password = os.environ.get("ROADGUARD_DEMO_OFFICER_PASSWORD")
        if not admin_password or not officer_password:
            raise CommandError("Set both ROADGUARD_DEMO_ADMIN_PASSWORD and ROADGUARD_DEMO_OFFICER_PASSWORD.")
        if admin_password == officer_password:
            raise CommandError("Set a different password for each demo role.")

        administrator = self.demo_user("demo_admin", User.Role.ADMIN, admin_password)
        officer = self.demo_user("demo_officer", User.Role.OFFICER, officer_password)
        vehicle, _ = VehicleRecord.objects.get_or_create(
            created_by=officer,
            plate_number="DEMO-0001",
            defaults={"description": "Fictional vehicle for academic demonstration."},
        )

        for number, (kind, location, notes, decision, simulated) in enumerate(DEMO_SCENARIOS, start=1):
            if ViolationIncident.objects.filter(
                created_by=officer, vehicle=vehicle, evidence_notes__endswith=notes
            ).exists():
                continue
            occurred_at = timezone.localtime(timezone.now() - timedelta(hours=number))
            form = IncidentForm(
                {
                    "vehicle": vehicle.pk,
                    "violation_type": kind,
                    "road_location": location,
                    "occurred_at": occurred_at.strftime("%Y-%m-%dT%H:%M"),
                    "evidence_notes": notes,
                },
                user=officer,
                simulated=simulated,
            )
            if not form.is_valid():
                raise CommandError(f"Demo scenario {number} failed validation: {form.errors.as_text()}")
            incident = save_new_incident(form=form, user=officer, simulated=simulated)
            if decision != ViolationIncident.Status.PENDING:
                decide_incident(
                    incident_id=incident.pk,
                    reviewer=administrator,
                    decision=decision,
                    notes="Reviewed for classroom demonstration using fictional evidence.",
                )

        self.stdout.write(self.style.SUCCESS("Demo accounts, sample incidents, and alerts are ready."))

    @staticmethod
    def demo_user(username, role, password):
        email = f"{username}@roadguard.example"
        staff = role == User.Role.ADMIN
        account, created = User.objects.get_or_create(
            username=username,
            defaults={
                "email": email,
                "first_name": "Demo",
                "last_name": "Administrator" if staff else "Officer",
                "role": role,
                "is_staff": staff,
            },
        )
        # Lock the account so overlapping seed runs cannot create duplicate samples.
        account = User.objects.select_for_update().get(pk=account.pk)
        if (account.email, account.role, account.is_staff, account.is_superuser, account.is_active) != (
            email, role, staff, False, True
        ):
            raise CommandError(f"The existing {username} account does not match the demo account.")
        if created or not account.check_password(password):
            try:
                validate_password(password, user=account)
            except ValidationError as error:
                raise CommandError(f"{username} password: {' '.join(error.messages)}") from error
            account.set_password(password)
            account.save(update_fields=["password"])
        return account
