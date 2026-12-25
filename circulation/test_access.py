from datetime import timedelta
from urllib.parse import quote

from django.test import Client, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import BookHold, BookLoan
from .test_catalogue import CirculationTestCase


class AccessTests(CirculationTestCase):
    def test_student_denied_staff_inventory(self):
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(self.url("staff-workspace")).status_code, 403)
        self.assertEqual(self.client.post(self.url("staff-copy-status", self.copy.pk), {"status": "unavailable"}).status_code, 403)

    def test_catalogue_is_closed_to_staff(self):
        self.client.force_login(self.staff)
        for name in ("catalogue", "catalogue-suggestions"):
            self.assertEqual(self.client.get(self.url(name)).status_code, 403)

    def test_visitor_can_search_catalogue_but_not_request(self):
        at = timezone.now()
        BookLoan.objects.create(copy=self.copy, student=self.other, checked_out_at=at, due_at=at + timedelta(days=14))
        response = self.client.get(self.url("catalogue"), {"q": "Database", "campus": "M"})
        self.assertContains(response, self.title.title)
        next_url = quote(f'{self.url("catalogue")}?q=Database&campus=M')
        self.assertContains(response, f'href="{reverse("signup")}?next={next_url}">Join to borrow</a>')
        self.assertNotContains(response, 'method="post"')
        self.assertNotContains(response, self.other.username)
        suggestions = self.client.get(self.url("catalogue-suggestions"), {"q": "Data", "campus": "M"})
        self.assertEqual(suggestions.json()["suggestions"][0]["title"], self.title.title)
        request_url = self.url("request-hold", self.title.pk)
        self.assertRedirects(
            self.client.post(request_url, {"campus": "M"}),
            f'{reverse("login")}?next={request_url}', fetch_redirect_response=False,
        )
        self.assertFalse(BookHold.objects.exists())

    def test_staff_write_csrf_and_method(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.staff)
        url = self.url("staff-copy-status", self.copy.pk)
        self.assertEqual(client.get(url).status_code, 405)
        self.assertEqual(client.post(url, {"status": "unavailable"}).status_code, 403)


    @override_settings(DEBUG=True)
    def test_borrower_and_staff_workflow_access(self):
        from uuid import uuid4
        from . import services

        hold = services.request_hold(self.student, self.title.pk, "M", request_token=uuid4())
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(self.url("my-library")), self.title.title)
        denied_hold = self.client.post(self.url("cancel-hold", hold.pk))
        self.assertContains(denied_hold, "Page unavailable", status_code=404)
        self.assertTemplateUsed(denied_hold, "404.html")
        self.assertEqual(self.client.get(self.url("staff-ready", hold.pk)).status_code, 403)
        self.assertEqual(self.client.get(self.url("staff-checkout")).status_code, 403)
        self.client.force_login(self.staff)
        services.mark_hold_ready(self.staff, hold.pk, self.copy.pk)
        loan = services.checkout(self.staff, self.student.pk, self.copy.pk, confirmation_token=uuid4(), hold_id=hold.pk)
        self.client.force_login(self.other)
        denied_loan = self.client.post(self.url("renew-loan", loan.pk))
        self.assertContains(denied_loan, "Page unavailable", status_code=404)
        self.assertTemplateUsed(denied_loan, "404.html")
        self.assertEqual(self.client.post(self.url("staff-return", loan.pk)).status_code, 403)
        self.client.force_login(self.student)
        self.assertContains(self.client.get(self.url("my-library")), self.title.title)
        self.assertEqual(self.client.get(self.url("cancel-hold", hold.pk)).status_code, 405)

    def test_mixed_role_and_malformed_request(self):
        from django.contrib.auth.models import Group
        self.client.force_login(self.student)
        self.assertEqual(self.client.post(self.url("request-hold", self.title.pk), {"campus": "M", "request_token": "bad"}).status_code, 400)
        self.student.groups.add(Group.objects.get(name="Staff"))
        self.assertEqual(self.client.get(self.url("my-library")).status_code, 403)
        self.assertEqual(self.client.get(self.url("staff-workspace")).status_code, 403)
