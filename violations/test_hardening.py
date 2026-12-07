"""PD3: adverse-input, authorization, exception and transaction regression tests.

These extend (not replace) the complete PD2 tests in violations/tests.py.
"""
from datetime import timedelta
from unittest.mock import patch

from django.test import Client, RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import AlertNotification, VehicleRecord, ViolationIncident
from .tests import RoadGuardFixture


class ViolationHardeningTests(RoadGuardFixture, TestCase):
    def test_valid_incident_persists(self):
        self.client.force_login(self.officer)
        response = self.client.post(reverse('violations:incident_create'), self.incident_data())
        self.assertEqual(response.status_code, 302)
        incident = ViolationIncident.objects.get(created_by=self.officer)
        self.assertEqual(incident.status, ViolationIncident.Status.PENDING)
        self.assertEqual(response.url, reverse('violations:incident_detail', args=[incident.pk]))

    def test_invalid_incident_rejected(self):
        self.client.force_login(self.officer)
        wrong = self.incident_data(road_location='a', evidence_notes='x')
        response = self.client.post(reverse('violations:incident_create'), wrong)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'at least 4 characters')
        self.assertEqual(ViolationIncident.objects.count(), 0)

    def test_login_required(self):
        for name in ('vehicle_create', 'incident_create', 'incident_list', 'review_queue', 'alert_list'):
            with self.subTest(route=name):
                url = reverse(f'violations:{name}')
                response = self.client.get(url)
                self.assertEqual(response.status_code, 302)
                self.assertIn(reverse('login'), response.url)

    def test_foreign_record_denied(self):
        foreign = ViolationIncident.objects.create(
            vehicle=self.vehicle_b, created_by=self.other,
            road_location='Cebu test road', violation_type=ViolationIncident.ViolationType.RED_LIGHT,
            occurred_at=timezone.now()-timedelta(hours=1), evidence_notes='An appropriate sample incident note.',
        )
        self.client.force_login(self.officer)
        for name, pk in (
            ('vehicle_detail', self.vehicle_b.pk),
            ('vehicle_edit', self.vehicle_b.pk),
            ('incident_detail', foreign.pk),
            ('incident_edit', foreign.pk),
            ('incident_delete', foreign.pk),
        ):
            with self.subTest(route=name):
                self.assertEqual(self.client.get(reverse(f'violations:{name}', args=[pk])).status_code, 404)

    def test_review_role_enforced(self):
        incident = ViolationIncident.objects.create(
            vehicle=self.vehicle_a, created_by=self.officer,
            road_location='Cebu test road', violation_type=ViolationIncident.ViolationType.RECKLESS,
            occurred_at=timezone.now()-timedelta(hours=1), evidence_notes='An appropriate sample incident note.',
        )
        self.client.force_login(self.officer)
        response = self.client.post(reverse('violations:review_incident', args=[incident.pk]), {
            'decision': 'APPROVED', 'review_notes': 'Trying to exceed my account permissions.'
        })
        self.assertEqual(response.status_code, 403)
        incident.refresh_from_db()
        self.assertEqual(incident.status, ViolationIncident.Status.PENDING)

    def test_get_delete_keeps_record(self):
        self.client.force_login(self.officer)
        url = reverse('violations:vehicle_delete', args=[self.vehicle_a.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertTrue(VehicleRecord.objects.filter(pk=self.vehicle_a.pk).exists())
        self.assertEqual(self.client.post(url).status_code, 302)
        self.assertFalse(VehicleRecord.objects.filter(pk=self.vehicle_a.pk).exists())

    def test_unsupported_method_405(self):
        self.client.force_login(self.officer)
        for name in ('vehicle_create', 'incident_create', 'incident_simulate'):
            with self.subTest(route=name):
                url = reverse(f'violations:{name}')
                self.assertEqual(self.client.put(url, data='malformed', content_type='text/plain').status_code, 405)

    def test_alert_actions_post_only(self):
        incident = ViolationIncident.objects.create(
            vehicle=self.vehicle_a, created_by=self.officer,
            road_location='Cebu test road', violation_type=ViolationIncident.ViolationType.RECKLESS,
            occurred_at=timezone.now()-timedelta(hours=1), evidence_notes='An appropriate sample incident note.',
        )
        alert = AlertNotification.objects.create(
            recipient=self.officer, incident=incident, kind=AlertNotification.Kind.NEW_INCIDENT,
            title='Test alert', content='Safe test content.',
        )
        self.client.force_login(self.officer)
        self.assertEqual(self.client.get(reverse('violations:alert_mark_read', args=[alert.pk])).status_code, 405)
        self.assertEqual(self.client.get(reverse('violations:alert_delete', args=[alert.pk])).status_code, 405)
        alert.refresh_from_db()
        self.assertIsNone(alert.read_at)

    def test_csrf_blocks_post(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.officer)
        response = client.post(reverse('violations:vehicle_create'), {'plate_number': 'NEW-5555'})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(VehicleRecord.objects.filter(plate_number='NEW-5555').exists())

    def test_road_location_escaped(self):
        injected = '<script>alert(1)</script>'
        incident = ViolationIncident.objects.create(
            vehicle=self.vehicle_a, created_by=self.officer,
            road_location=injected, violation_type=ViolationIncident.ViolationType.RECKLESS,
            occurred_at=timezone.now()-timedelta(hours=1), evidence_notes='An appropriate sample incident note.',
        )
        self.client.force_login(self.officer)
        response = self.client.get(reverse('violations:incident_detail', args=[incident.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(injected.encode(), response.content)
        self.assertIn(b'&lt;script&gt;', response.content)

    def test_search_uses_orm(self):
        self.client.force_login(self.officer)
        response = self.client.get(reverse('violations:vehicle_list'), {'q': "' OR 1=1 --"})
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, self.vehicle_b.plate_number)

    def test_atomic_rollback_on_alert_error(self):
        self.client.force_login(self.officer)
        with patch('violations.services.AlertNotification.objects.bulk_create', side_effect=RuntimeError('test simulated failure')):
            with self.assertRaisesRegex(RuntimeError, 'test simulated failure'):
                self.client.post(reverse('violations:incident_create'), self.incident_data())
        self.assertEqual(ViolationIncident.objects.count(), 0)
        self.assertEqual(AlertNotification.objects.count(), 0)

    @override_settings(DEBUG=False, SECURE_SSL_REDIRECT=False)
    def test_unknown_ids_custom_404(self):
        self.client.force_login(self.officer)
        for url in ('/this-page-does-not-exist/', reverse('violations:incident_detail', args=[999999])):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 404)
                self.assertIn(b'Page not found', response.content)
                self.assertNotIn(b'Traceback', response.content)

    def test_custom_500_no_data_access(self):
        from roadguard.error_views import server_error
        response = server_error(RequestFactory().get('/'))
        self.assertEqual(response.status_code, 500)
        self.assertIn(b'Something went wrong', response.content)
        self.assertNotIn(b'Traceback', response.content)
