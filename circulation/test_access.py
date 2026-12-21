from django.test import Client

from .test_catalogue import CirculationTestCase


class AccessTests(CirculationTestCase):
    def test_student_denied_staff_inventory(self):
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(self.url("staff-workspace")).status_code, 403)
        self.assertEqual(self.client.post(self.url("staff-copy-status", self.copy.pk), {"status": "unavailable"}).status_code, 403)

    def test_catalogue_requires_student(self):
        self.assertEqual(self.client.get(self.url("catalogue")).status_code, 302)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(self.url("catalogue")).status_code, 403)

    def test_staff_write_csrf_and_method(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.staff)
        url = self.url("staff-copy-status", self.copy.pk)
        self.assertEqual(client.get(url).status_code, 405)
        self.assertEqual(client.post(url, {"status": "unavailable"}).status_code, 403)

