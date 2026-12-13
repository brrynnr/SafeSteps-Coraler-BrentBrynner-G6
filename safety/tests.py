import time
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import CheckinRecord, Child, ChildAccess, SafetyZone

User = get_user_model()
PASSWORD = "Testpass123"


def make_user(email, account_type, name="Test User"):
    return User.objects.create_user(email=email, password=PASSWORD, full_name=name, account_type=account_type)


def make_child(guardian, name="Allen"):
    born = date.today() - timedelta(days=365 * 8)
    child = Child.objects.create(first_name=name, birth_date=born, created_by=guardian)
    ChildAccess.objects.create(child=child, user=guardian, access_role="GUARDIAN", assigned_by=guardian)
    return child


def make_zone(child, guardian, name="Home"):
    return SafetyZone.objects.create(child=child, zone_name=name, zone_type="HOME", latitude=10.3157, longitude=123.8854, radius_m=100, created_by=guardian)


def give_access(child, user, by):
    return ChildAccess.objects.create(child=child, user=user, access_role="CAREGIVER", assigned_by=by)


class BaseCase(TestCase):
    def setUp(self):
        self.guardian = make_user("guardian@test.com", "GUARDIAN", "Guardian One")
        self.other_guardian = make_user("other@test.com", "GUARDIAN", "Guardian Two")
        self.caregiver = make_user("caregiver@test.com", "CAREGIVER", "Care Giver")
        self.child = make_child(self.guardian)
        self.zone = make_zone(self.child, self.guardian)

    def login(self, user):
        self.client.login(username=user.email, password=PASSWORD)


class ChildAndZoneTests(BaseCase):
    def test_create_child_valid(self):
        self.login(self.guardian)
        born = (date.today() - timedelta(days=365 * 6)).isoformat()
        data = {"first_name": "Mia", "birth_date": born, "notes": ""}
        resp = self.client.post(reverse("safety:child_create"), data)
        self.assertEqual(resp.status_code, 302)
        mia = Child.objects.get(first_name="Mia")
        self.assertTrue(ChildAccess.objects.filter(child=mia, user=self.guardian, access_role="GUARDIAN").exists())

    def test_create_child_rejects_adult(self):
        self.login(self.guardian)
        born = (date.today() - timedelta(days=365 * 20)).isoformat()
        data = {"first_name": "Old", "birth_date": born, "notes": ""}
        resp = self.client.post(reverse("safety:child_create"), data)
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(Child.objects.filter(first_name="Old").exists())

    def test_create_child_rejects_future_birth_date(self):
        self.login(self.guardian)
        born = (date.today() + timedelta(days=10)).isoformat()
        data = {"first_name": "Future", "birth_date": born, "notes": ""}
        resp = self.client.post(reverse("safety:child_create"), data)
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(Child.objects.filter(first_name="Future").exists())

    def test_zone_radius_out_of_range_rejected(self):
        self.login(self.guardian)
        data = {"zone_name": "Tiny", "zone_type": "SCHOOL", "address": "", "latitude": "10.3", "longitude": "123.8", "radius_m": "10", "is_active": "on"}
        resp = self.client.post(reverse("safety:zone_create", args=[self.child.pk]), data)
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(SafetyZone.objects.filter(zone_name="Tiny").exists())

    def test_duplicate_zone_name_rejected(self):
        self.login(self.guardian)
        data = {"zone_name": "Home", "zone_type": "HOME", "address": "", "latitude": "10.3", "longitude": "123.8", "radius_m": "100", "is_active": "on"}
        resp = self.client.post(reverse("safety:zone_create", args=[self.child.pk]), data)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(SafetyZone.objects.filter(child=self.child, zone_name__iexact="Home").count(), 1)

    def test_archive_child_requires_post(self):
        self.login(self.guardian)
        self.client.get(reverse("safety:child_archive", args=[self.child.pk]))
        self.child.refresh_from_db()
        self.assertEqual(self.child.status, "ACTIVE")
        self.client.post(reverse("safety:child_archive", args=[self.child.pk]))
        self.child.refresh_from_db()
        self.assertEqual(self.child.status, "ARCHIVED")


class AccessControlTests(BaseCase):
    def test_child_list_requires_login(self):
        resp = self.client.get(reverse("safety:child_list"))
        self.assertEqual(resp.status_code, 302)
        self.assertIn(reverse("accounts:login"), resp.url)

    def test_checkin_requires_login(self):
        resp = self.client.get(reverse("safety:checkin_record", args=[self.child.pk]))
        self.assertEqual(resp.status_code, 302)
        self.assertIn(reverse("accounts:login"), resp.url)

    def test_guardian_cannot_view_another_guardians_child(self):
        self.login(self.other_guardian)
        resp = self.client.get(reverse("safety:child_detail", args=[self.child.pk]))
        self.assertEqual(resp.status_code, 404)

    def test_guardian_cannot_edit_another_guardians_child(self):
        self.login(self.other_guardian)
        data = {"first_name": "Hacked", "birth_date": "2018-01-01", "notes": ""}
        resp = self.client.post(reverse("safety:child_edit", args=[self.child.pk]), data)
        self.assertEqual(resp.status_code, 404)
        self.child.refresh_from_db()
        self.assertEqual(self.child.first_name, "Allen")

    def test_unrelated_user_cannot_checkin_for_child(self):
        self.login(self.other_guardian)
        resp = self.client.get(reverse("safety:checkin_record", args=[self.child.pk]))
        self.assertEqual(resp.status_code, 404)

    def test_caregiver_cannot_manage_children(self):
        self.login(self.caregiver)
        resp = self.client.get(reverse("safety:child_list"))
        self.assertEqual(resp.status_code, 302)
        resp = self.client.post(reverse("safety:child_archive", args=[self.child.pk]))
        self.assertEqual(resp.status_code, 302)
        self.child.refresh_from_db()
        self.assertEqual(self.child.status, "ACTIVE")

    def test_revoked_caregiver_loses_access(self):
        give_access(self.child, self.caregiver, self.guardian)
        url = reverse("safety:checkin_history", args=[self.child.pk])
        self.login(self.caregiver)
        self.assertEqual(self.client.get(url).status_code, 200)
        self.login(self.guardian)
        acc = ChildAccess.objects.get(child=self.child, user=self.caregiver)
        self.client.post(reverse("safety:caregiver_revoke", args=[self.child.pk, acc.pk]))
        self.login(self.caregiver)
        self.assertEqual(self.client.get(url).status_code, 404)


class CheckinTests(BaseCase):
    def post_checkin(self, event):
        data = {"zone": self.zone.pk, "event_type": event, "activity_type": "SCHOOL"}
        return self.client.post(reverse("safety:checkin_record", args=[self.child.pk]), data)

    def test_checkin_valid_saves_server_fields(self):
        self.login(self.guardian)
        resp = self.post_checkin("CHECK_IN")
        self.assertEqual(resp.status_code, 302)
        rec = CheckinRecord.objects.get()
        self.assertEqual(rec.recorded_by, self.guardian)
        self.assertEqual(rec.source, "GUARDIAN")
        self.assertIsNotNone(rec.recorded_at)

    def test_double_checkin_rejected(self):
        self.login(self.guardian)
        self.post_checkin("CHECK_IN")
        resp = self.post_checkin("CHECK_IN")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(CheckinRecord.objects.count(), 1)

    def test_checkout_without_checkin_rejected(self):
        self.login(self.guardian)
        resp = self.post_checkin("CHECK_OUT")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(CheckinRecord.objects.count(), 0)

    def test_checkin_at_inactive_zone_rejected(self):
        self.zone.is_active = False
        self.zone.save()
        self.login(self.guardian)
        resp = self.post_checkin("CHECK_IN")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(CheckinRecord.objects.count(), 0)

    def test_caregiver_checkin_is_recorded_as_caregiver(self):
        give_access(self.child, self.caregiver, self.guardian)
        self.login(self.caregiver)
        self.post_checkin("CHECK_IN")
        self.assertEqual(CheckinRecord.objects.get().source, "CAREGIVER")


class ErrorAndSessionTests(BaseCase):
    def test_unknown_url_uses_custom_404(self):
        resp = self.client.get("/this/does/not/exist/")
        self.assertEqual(resp.status_code, 404)
        self.assertContains(resp, "Page not found", status_code=404)

    def test_invalid_child_id_returns_404_not_crash(self):
        self.login(self.guardian)
        resp = self.client.get(reverse("safety:child_detail", args=[99999]))
        self.assertEqual(resp.status_code, 404)

    def test_session_expires_after_12_hours(self):
        self.login(self.guardian)
        self.assertEqual(self.client.get(reverse("safety:child_list")).status_code, 200)
        session = self.client.session
        session["session_started"] = int(time.time()) - (12 * 60 * 60 + 60)
        session.save()
        resp = self.client.get(reverse("safety:child_list"))
        self.assertEqual(resp.status_code, 302)

    def test_login_blocks_open_redirect(self):
        url = reverse("accounts:login") + "?next=https://evil.example.com/"
        resp = self.client.post(url, {"email": self.guardian.email, "password": PASSWORD})
        self.assertEqual(resp.status_code, 302)
        self.assertNotIn("evil.example.com", resp.url)