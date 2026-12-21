from datetime import timedelta
from uuid import uuid4
from unittest.mock import patch

from django.test import Client
from django.utils import timezone

from . import services
from .models import BookCopy, BookHold, BookLoan, BookTitle, CirculationEvent
from .test_catalogue import CirculationTestCase


class StudentSearchTests(CirculationTestCase):
    def test_suggestions_respect_campus_role_and_metadata_privacy(self):
        BookTitle.objects.create(catalogue_code="OTHER", title="Database only metadata",
                                 author="Writer", subject="Computing")
        self.client.force_login(self.student)
        url = self.url("catalogue-suggestions")
        response = self.client.get(url, {"q": "Data", "campus": "M"})
        self.assertEqual(response.json(), {"suggestions": [{
            "title": self.title.title, "author": self.title.author, "subject": self.title.subject,
        }]})
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertEqual(self.client.get(url, {"q": "Data", "campus": "X"}).status_code, 400)
        self.assertEqual(self.client.get(url, {"q": "Ellis", "campus": "S"}).json()["suggestions"][0]["title"], self.title.title)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(url, {"q": "Data", "campus": "M"}).status_code, 403)

    def test_existing_request_disables_duplicate_request_only_at_same_campus(self):
        services.request_hold(self.student, self.title.pk, "M", request_token=uuid4())
        self.client.force_login(self.student)
        melbourne = self.client.get(self.url("catalogue"), {"campus": "M"})
        self.assertContains(melbourne, "View request")
        self.assertNotContains(melbourne, self.url("request-hold", self.title.pk))
        sydney = self.client.get(self.url("catalogue"), {"campus": "S"})
        self.assertContains(sydney, self.url("request-hold", self.title.pk))

    def test_no_available_copy_offers_waitlist(self):
        BookCopy.objects.filter(pk=self.copy.pk).update(status=BookCopy.Status.UNAVAILABLE)
        self.client.force_login(self.student)
        self.assertContains(self.client.get(self.url("catalogue"), {"campus": "M"}), "Join waitlist")


class StaffWorkspaceTests(CirculationTestCase):
    def setUp(self):
        self.client.force_login(self.staff)
        self.workspace = self.url("staff-workspace")

    def create_title(self, code, title):
        return BookTitle.objects.create(catalogue_code=code, title=title, author="A", subject="S")

    def test_tabs_render_only_selected_panel_and_inventory_groups_all_copies(self):
        BookCopy.objects.create(title=self.title, code="M-02", campus="M", location="Shelf B")
        response = self.client.get(self.workspace, {"tab": "copies", "q": "M-01"})
        self.assertContains(response, self.title.title, count=1)
        self.assertNotContains(response, "Inventory code" + " M-02")
        row = response.context["page"].object_list[0]
        self.assertEqual((row.copy_count, row.available_count, row.melbourne_available, row.sydney_available), (3, 3, 2, 1))
        self.assertNotContains(response, 'id="staff-tab-heading">Hold queue')
        self.assertContains(response, "Manage copies")
        detail = self.client.get(self.workspace, {"tab": "copies", "title": self.title.pk})
        self.assertContains(detail, "M-01")
        self.assertContains(detail, "M-02")
        self.assertContains(detail, "S-01")
        self.assertContains(detail, self.url("staff-copy-edit", self.copy.pk))

    def test_loan_filters_and_sort_orders(self):
        now = timezone.now()
        other_title = self.create_title("ALPHA", "alpha")
        other_copy = BookCopy.objects.create(title=other_title, code="M-A", campus="M", location="Shelf")
        old = BookLoan.objects.create(student=self.student, copy=self.copy,
                                      checked_out_at=now-timedelta(days=20), due_at=now-timedelta(days=1))
        new = BookLoan.objects.create(student=self.other, copy=other_copy,
                                      checked_out_at=now-timedelta(days=1), due_at=now+timedelta(days=5))
        with patch("circulation.views.clock.now", return_value=now):
            def page(**params):
                return self.client.get(self.workspace, {"tab": "loans", **params})
            self.assertEqual(list(page().context["page"]), [old, new])
            self.assertEqual(list(page(filter="overdue").context["page"]), [old])
            self.assertEqual(list(page(filter="current").context["page"]), [new])
            self.assertEqual(list(page(sort="latest").context["page"]), [new, old])
            self.assertEqual(list(page(sort="alphabetical").context["page"]), [new, old])
            self.assertContains(page(), 'class="status-warning"')
            self.assertNotContains(page(filter="current"), 'class="status-warning"')

    def test_audit_requires_title_and_includes_all_its_event_types(self):
        other_title = self.create_title("OTHER", "Other secret title")
        other_copy = BookCopy.objects.create(title=other_title, code="OTHER-COPY", campus="M", location="Shelf")
        at = timezone.now()
        hold = services.request_hold(self.student, self.title.pk, "M", request_token=uuid4())
        CirculationEvent.objects.create(kind=CirculationEvent.Kind.COPY_STATUS, at=at, copy=other_copy,
                                        actor=self.staff, reason="Other title audit")
        CirculationEvent.objects.create(kind=CirculationEvent.Kind.COPY_STATUS, at=at, copy=self.sydney,
                                        actor=self.staff, reason="Selected title audit")
        self.assertNotContains(self.client.get(self.workspace, {"tab": "audit"}), "Selected title audit")
        result = self.client.get(self.workspace, {"tab": "audit", "q": "Database"})
        self.assertEqual(result.context["selected_title"], self.title)
        self.assertContains(result, "Selected title audit")
        self.assertContains(result, f"Hold #{hold.pk}")
        self.assertNotContains(result, "Other title audit")

    def test_title_and_bulk_copy_registration_preserve_individual_inventory(self):
        response = self.client.post(self.url("staff-title-add"), {
            "catalogue_code": "BATCH", "title": "New title", "author": "Author", "subject": "Study",
            "quantity": 3, "campus": "M", "location": "Shelf B",
        })
        self.assertEqual(response.status_code, 302)
        title = BookTitle.objects.get(catalogue_code="BATCH")
        self.assertEqual(title.copies.filter(campus="M", status=BookCopy.Status.AVAILABLE).count(), 3)
        response = self.client.post(self.url("staff-title-copies-add", title.pk), {
            "quantity": 2, "campus": "S", "location": "Shelf C",
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(title.copies.count(), 5)
        self.assertEqual(title.copies.values("code").distinct().count(), 5)
        self.assertEqual(CirculationEvent.objects.filter(copy__title=title).count(), 5)
        response = self.client.post(self.url("staff-title-copies-add", title.pk), {
            "quantity": -1, "campus": "M", "location": "Shelf",
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(title.copies.count(), 5)
        response = self.client.post(self.url("staff-title-add"), {
            "catalogue_code": "INVALID", "title": "Invalid", "author": "Author", "subject": "Study",
            "quantity": 2, "campus": "M", "location": "",
        })
        self.assertEqual(response.status_code, 400)
        self.assertFalse(BookTitle.objects.filter(catalogue_code="INVALID").exists())

    def test_batch_role_and_csrf_protection(self):
        url = self.url("staff-title-copies-add", self.title.pk)
        self.client.force_login(self.student)
        self.assertEqual(self.client.post(url, {"quantity": 1, "campus": "M", "location": "Shelf"}).status_code, 403)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.staff)
        self.assertEqual(client.post(url, {"quantity": 1, "campus": "M", "location": "Shelf"}).status_code, 403)


    def test_hold_queue_explains_unavailable_and_out_of_order_actions(self):
        first = services.request_hold(self.student, self.title.pk, "M", request_token=uuid4())
        second = services.request_hold(self.other, self.title.pk, "M", request_token=uuid4())
        response = self.client.get(self.workspace, {"tab": "holds"})
        self.assertContains(response, self.url("staff-ready", first.pk))
        self.assertNotContains(response, self.url("staff-ready", second.pk))
        self.assertContains(response, "Earlier request in queue.")
        BookCopy.objects.filter(pk=self.copy.pk).update(status=BookCopy.Status.UNAVAILABLE)
        response = self.client.get(self.workspace, {"tab": "holds"})
        self.assertNotContains(response, self.url("staff-ready", first.pk))
        self.assertContains(response, "Waiting for an available copy.")
