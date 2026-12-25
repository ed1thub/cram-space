from datetime import timedelta
from uuid import uuid4
from unittest.mock import patch

from django.contrib.auth.models import User
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from accounts.models import MemberProfile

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

    def test_expired_request_allows_a_new_request_without_collecting_stale_copy(self):
        hold = services.request_hold(self.student, self.title.pk, "M", request_token=uuid4())
        ready = services.mark_hold_ready(self.staff, hold.pk, self.copy.pk)
        self.client.force_login(self.student)
        with patch("circulation.clock.now", return_value=ready.expires_at):
            activity = self.client.get(self.url("my-library"))
            self.assertContains(activity, "Request again")
            self.assertNotContains(activity, f"Collect copy {self.copy.code}")
            catalogue = self.client.get(self.url("catalogue"), {"campus": "M"})
            self.assertContains(catalogue, self.url("request-hold", self.title.pk))
            self.assertNotContains(catalogue, "Request already placed")
            response = self.client.post(self.url("request-hold", self.title.pk), {"campus": "M", "request_token": uuid4()})
            self.assertEqual(response.status_code, 302)
        hold.refresh_from_db()
        self.assertEqual(hold.status, BookHold.Status.EXPIRED)

    def test_student_history_includes_only_owned_returned_books_and_closed_requests(self):
        mine = services.request_hold(self.student, self.title.pk, "M", request_token=uuid4())
        services.mark_hold_ready(self.staff, mine.pk, self.copy.pk)
        own_loan = services.checkout(self.staff, self.student.pk, self.copy.pk, confirmation_token=uuid4(), hold_id=mine.pk)
        services.return_loan(self.staff, own_loan.pk)
        other = services.request_hold(self.other, self.title.pk, "S", request_token=uuid4())
        services.mark_hold_ready(self.staff, other.pk, self.sydney.pk)
        other_loan = services.checkout(self.staff, self.other.pk, self.sydney.pk, confirmation_token=uuid4(), hold_id=other.pk)
        services.return_loan(self.staff, other_loan.pk)
        self.client.force_login(self.student)
        response = self.client.get(self.url("my-library"), {"view": "history"})
        self.assertEqual(list(response.context["past_loans"]), [own_loan])
        self.assertEqual(list(response.context["past_holds"]), [BookHold.objects.get(pk=mine.pk)])
        self.assertContains(response, self.copy.code)
        self.assertNotContains(response, self.sydney.code)

    def test_waiting_student_blocks_renewal_control_for_both_roles(self):
        loan = services.checkout(self.staff, self.student.pk, self.copy.pk, confirmation_token=uuid4())
        hold = services.request_hold(self.other, self.title.pk, "M", request_token=uuid4())
        for user, url in ((self.student, self.url("my-library")), (self.staff, self.url("staff-workspace") + "?tab=loans")):
            self.client.force_login(user)
            blocked = self.client.get(url)
            self.assertNotContains(blocked, self.url("renew-loan", loan.pk))
            self.assertContains(blocked, "Another member is waiting")
        services.cancel_hold(self.other, hold.pk)
        self.assertContains(self.client.get(self.url("staff-workspace"), {"tab": "loans"}), self.url("renew-loan", loan.pk))


class StaffWorkspaceTests(CirculationTestCase):
    def setUp(self):
        self.client.force_login(self.staff)
        self.workspace = self.url("staff-workspace")

    def create_title(self, code, title):
        return BookTitle.objects.create(catalogue_code=code, title=title, author="A", subject="S")

    def test_filtered_book_list_context_survives_copy_edit(self):
        filtered = self.client.get(self.workspace, {"tab": "books", "q": "Database"})
        self.assertContains(filtered, f"?tab=books&amp;title={self.title.pk}&amp;book_q=Database")
        detail = self.client.get(self.workspace, {"tab": "books", "title": self.title.pk, "book_q": "Database"})
        self.assertContains(detail, '?tab=books&amp;q=Database')
        edit_url = self.url("staff-copy-edit", self.copy.pk)
        response = self.client.get(edit_url, {"book_q": "Database"})
        self.assertContains(response, f"{self.copy.code} · {self.title.title} · Melbourne")
        self.assertContains(response, 'name="book_q" value="Database"')
        response = self.client.post(edit_url, {"location": "New shelf", "book_q": "Database"})
        self.assertRedirects(response, f"{self.workspace}?tab=books&title={self.title.pk}&book_q=Database", fetch_redirect_response=False)

    def test_checkout_back_preserves_loan_filter_and_sort_even_on_validation_error(self):
        params = {"tab": "loans", "q": "Database", "campus": "M", "filter": "overdue", "sort": "alphabetical"}
        checkout = self.url("staff-checkout")
        expected = f"{self.workspace}?tab=loans&q=Database&filter=overdue&sort=alphabetical&campus=M"
        response = self.client.get(checkout, params)
        self.assertEqual(response.context["back_url"], expected)
        self.assertContains(response, 'name="tab" value="loans"')
        response = self.client.post(checkout, {**params, "confirmation_token": uuid4(), "student": "", "copy_code": ""})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.context["back_url"], expected)

    def test_expired_ready_hold_has_one_clear_status_and_no_checkout_action(self):
        hold = services.request_hold(self.student, self.title.pk, "M", request_token=uuid4())
        ready = services.mark_hold_ready(self.staff, hold.pk, self.copy.pk)
        with patch("circulation.clock.now", return_value=ready.expires_at):
            response = self.client.get(self.workspace, {"tab": "holds"})
        self.assertContains(response, "Pickup expired")
        self.assertNotContains(response, "Ready for pickup")
        self.assertNotContains(response, f"hold={hold.pk}")

    def test_tabs_render_only_selected_panel_and_inventory_groups_all_copies(self):
        BookCopy.objects.create(title=self.title, code="M-02", campus="M", location="Shelf B")
        response = self.client.get(self.workspace, {"tab": "books", "q": "M-01"})
        self.assertContains(response, self.title.title, count=1)
        self.assertNotContains(response, "Inventory code" + " M-02")
        row = response.context["page"].object_list[0]
        self.assertEqual((row.copy_count, row.available_count, row.melbourne_available, row.sydney_available), (3, 3, 2, 1))
        self.assertNotContains(response, 'id="staff-tab-heading">Hold queue')
        self.assertContains(response, ">Manage book</a>", count=1)
        self.assertEqual([key for key, _ in response.context["tabs"]], ["holds", "loans", "books"])
        detail = self.client.get(self.workspace, {"tab": "books", "title": self.title.pk})
        self.assertContains(detail, "M-01")
        self.assertContains(detail, "M-02")
        self.assertContains(detail, "S-01")
        self.assertContains(detail, self.url("staff-copy-edit", self.copy.pk))
        self.assertContains(detail, "Activity history")
        self.assertContains(detail, "Edit book details")
        self.assertContains(detail, self.url("staff-title-copies-add", self.title.pk))
        self.assertContains(self.client.get(self.workspace, {"tab": "copies", "title": self.title.pk}), "M-01")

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

    def overdue_loan(self, student, code, days=-1):
        now = timezone.now()
        copy = BookCopy.objects.create(title=self.title, code=code, campus="M", location="Shelf")
        return BookLoan.objects.create(student=student, copy=copy, checked_out_at=now - timedelta(days=20),
                                       due_at=now + timedelta(days=days))

    def test_overdue_loan_rows_show_contact_details(self):
        User.objects.filter(pk=self.student.pk).update(email="late@example.com")
        MemberProfile.objects.create(user=self.student, address="9 <Late> Street", phone="0400 111 222")
        loan = self.overdue_loan(self.student, "M-LATE")
        page = self.client.get(self.workspace, {"tab": "loans"})
        for text in ("Email: late@example.com", "Phone: 0400 111 222", "Address: 9 &lt;Late&gt; Street"):
            self.assertContains(page, text)
        for tab in ("holds", "books"):
            self.assertNotContains(self.client.get(self.workspace, {"tab": tab}), "late@example.com")
        BookLoan.objects.filter(pk=loan.pk).update(due_at=timezone.now() + timedelta(days=5))
        current = self.client.get(self.workspace, {"tab": "loans"})
        for text in ("late@example.com", "0400 111 222", "Late&gt; Street", "Address:"):
            self.assertNotContains(current, text)

    def test_overdue_contact_without_profile_and_no_query_per_row(self):
        self.overdue_loan(self.student, "M-LATE-1")

        def queries():
            with CaptureQueriesContext(connection) as context:
                response = self.client.get(self.workspace, {"tab": "loans"})
            for text in ("Email: Not given", "Phone: Not given", "Address: Not given"):
                self.assertContains(response, text)
            return len(context.captured_queries)

        one = queries()
        MemberProfile.objects.create(user=self.other, address="2 Other Street")
        self.overdue_loan(self.other, "M-LATE-2")
        self.overdue_loan(self.other, "M-LATE-3")
        self.assertEqual(queries(), one)

    def test_pages_do_not_query_once_per_title_or_loan(self):
        self.client.force_login(self.staff)
        pages = ((self.staff, "staff-workspace", {"tab": "holds"}), (self.staff, "staff-workspace", {"tab": "loans"}),
                 (self.student, "catalogue", {"campus": "M"}), (self.student, "my-library", {}))

        def add(start, count):
            for number in range(start, start + count):
                title = BookTitle.objects.create(title=f"T{number}", author="A", subject="S", catalogue_code=f"Q-{number}")
                copy = BookCopy.objects.create(title=title, campus="M", code=f"Q-{number}", location="Shelf",
                                               status=BookCopy.Status.ON_LOAN)
                at = timezone.now()
                BookLoan.objects.create(student=self.student, copy=copy, checked_out_at=at,
                                        due_at=at + timedelta(days=5), confirmation_token=uuid4())
                BookHold.objects.create(student=self.other, title=title, campus="M", requested_at=at, request_token=uuid4())

        def count(user, name, query):
            self.client.force_login(user)
            with CaptureQueriesContext(connection) as queries:
                self.assertEqual(self.client.get(self.url(name), query).status_code, 200)
            return len(queries)

        add(0, 1)
        few = [count(*page) for page in pages]
        add(1, 5)
        self.assertEqual([count(*page) for page in pages], few)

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
        result = self.client.get(self.workspace, {"tab": "books", "title": self.title.pk, "view": "activity"})
        self.assertEqual(result.context["selected_title"], self.title)
        self.assertContains(result, "Selected title audit")
        self.assertContains(result, f"Hold #{hold.pk}")
        self.assertNotContains(result, "Other title audit")
        legacy = self.client.get(self.workspace, {"tab": "audit", "q": "Database"})
        self.assertContains(legacy, "Selected title audit")

    def test_add_book_assigns_optional_reference_and_opens_correct_book(self):
        url = self.url("staff-title-add")
        token = self.client.get(url).context["form"]["registration_token"].value()
        response = self.client.post(url, {"title": "New catalogue book", "author": "Author", "subject": "Study", "registration_token": token})
        book = BookTitle.objects.get(title="New catalogue book")
        self.assertTrue(book.catalogue_code.startswith("BOOK-"))
        self.assertRedirects(response, self.workspace + f"?tab=books&title={book.pk}")
        detail = self.client.get(response.url)
        self.assertContains(detail, "No physical copies yet")
        self.assertContains(detail, self.url("staff-title-copies-add", book.pk))
        form = self.client.get(self.url("staff-copy-add"), {"title": book.pk}).context["form"]
        self.assertEqual(form["title"].value(), book.pk)

    def test_title_and_bulk_copy_registration_preserve_individual_inventory(self):
        response = self.client.post(self.url("staff-title-add"), {
            "catalogue_code": "BATCH", "title": "New title", "author": "Author", "subject": "Study",
            "quantity": 3, "campus": "M", "location": "Shelf B", "registration_token": uuid4(),
        })
        self.assertEqual(response.status_code, 302)
        title = BookTitle.objects.get(catalogue_code="BATCH")
        self.assertEqual(title.copies.filter(campus="M", status=BookCopy.Status.AVAILABLE).count(), 3)
        response = self.client.post(self.url("staff-title-copies-add", title.pk), {
            "quantity": 2, "campus": "S", "location": "Shelf C", "registration_token": uuid4(),
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(title.copies.count(), 5)
        self.assertEqual(title.copies.values("code").distinct().count(), 5)
        self.assertEqual(CirculationEvent.objects.filter(copy__title=title).count(), 5)
        response = self.client.post(self.url("staff-title-copies-add", title.pk), {
            "quantity": -1, "campus": "M", "location": "Shelf", "registration_token": uuid4(),
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(title.copies.count(), 5)
        response = self.client.post(self.url("staff-title-add"), {
            "catalogue_code": "INVALID", "title": "Invalid", "author": "Author", "subject": "Study",
            "quantity": 2, "campus": "M", "location": "", "registration_token": uuid4(),
        })
        self.assertEqual(response.status_code, 400)
        self.assertFalse(BookTitle.objects.filter(catalogue_code="INVALID").exists())

    def test_initial_book_and_copy_batch_submission_cannot_duplicate_inventory(self):
        url = self.url("staff-title-add")
        token = self.client.get(url).context["form"]["registration_token"].value()
        data = {"title": "Replay book", "author": "Author", "subject": "Study", "registration_token": token,
                "quantity": 2, "campus": "M", "location": "Shelf"}
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.assertEqual(self.client.post(url, data).status_code, 400)
        self.assertEqual(BookTitle.objects.filter(title="Replay book").count(), 1)
        book = BookTitle.objects.get(title="Replay book")
        self.assertEqual(book.copies.count(), 2)
        self.assertEqual(CirculationEvent.objects.filter(copy__title=book).count(), 2)

    def test_isbn_checksums_and_optional_value(self):
        url = self.url("staff-title-edit", self.title.pk)
        data = {"title": self.title.title, "author": self.title.author, "subject": self.title.subject}
        for value, expected in (("0-306-40615-2", "0306406152"), ("978-0-306-40615-7", "9780306406157"), ("", "")):
            self.assertEqual(self.client.post(url, {**data, "isbn": value}).status_code, 302)
            self.title.refresh_from_db()
            self.assertEqual(self.title.isbn, expected)
        for value in ("invented", "9780306406158", "0306406153"):
            self.assertEqual(self.client.post(url, {**data, "isbn": value}).status_code, 400)
            self.title.refresh_from_db()
            self.assertEqual(self.title.isbn, "")

    def test_batch_retry_reuses_original_registration_and_rejects_changed_payload(self):
        url = self.url("staff-title-copies-add", self.title.pk)
        token = self.client.get(url).context["form"]["registration_token"].value()
        data = {"quantity": 3, "campus": "M", "location": "Shelf B", "registration_token": token}
        for _ in range(2):
            self.assertEqual(self.client.post(url, data).status_code, 302)
        self.assertEqual(self.title.copies.count(), 5)
        self.assertEqual(CirculationEvent.objects.filter(copy__title=self.title).count(), 3)
        self.assertEqual(self.client.post(url, {**data, "quantity": 4}).status_code, 409)
        self.assertEqual(self.title.copies.count(), 5)

    def test_single_copy_registration_is_audited(self):
        response = self.client.post(self.url("staff-copy-add"), {"code": "M-new", "title": self.title.pk, "campus": "M", "location": "Shelf"})
        self.assertEqual(response.status_code, 302)
        copy = BookCopy.objects.get(code="M-NEW")
        self.assertTrue(copy.events.filter(kind=CirculationEvent.Kind.COPY_STATUS, actor=self.staff).exists())

    def test_staff_can_filter_holds_and_loans_by_library(self):
        hold_m = services.request_hold(self.student, self.title.pk, "M", request_token=uuid4())
        hold_s = services.request_hold(self.other, self.title.pk, "S", request_token=uuid4())
        self.assertEqual(list(self.client.get(self.workspace, {"tab": "holds", "campus": "M"}).context["page"]), [hold_m])
        for hold, copy in ((hold_m, self.copy), (hold_s, self.sydney)):
            services.mark_hold_ready(self.staff, hold.pk, copy.pk)
            services.checkout(self.staff, hold.student_id, copy.pk, confirmation_token=uuid4(), hold_id=hold.pk)
        loans = self.client.get(self.workspace, {"tab": "loans", "campus": "S"}).context["page"]
        self.assertEqual([loan.copy_id for loan in loans], [self.sydney.pk])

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


class StaffSuggestionTests(CirculationTestCase):
    def suggest(self, **params):
        return [item["title"] for item in self.client.get(self.url("staff-suggestions"), params).json()["suggestions"]]

    def test_only_staff_can_read_suggestions(self):
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(self.url("staff-suggestions"), {"tab": "books", "q": "a"}).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(self.url("staff-suggestions"), {"tab": "books", "q": "a"}).status_code, 302)

    def test_hold_and_loan_suggestions_follow_the_open_tab_and_library(self):
        self.client.force_login(self.staff)
        name = self.student.username
        self.assertEqual(self.suggest(tab="holds", q=name), [])
        hold = services.request_hold(self.student, self.title.pk, "M", request_token=uuid4())
        self.assertEqual(self.suggest(tab="holds", q=name), [name])
        self.assertEqual(self.suggest(tab="holds", q=name, campus="S"), [])
        self.assertEqual(self.suggest(tab="loans", q=name), [])
        services.mark_hold_ready(self.staff, hold.pk, self.copy.pk)
        services.checkout(self.staff, self.student.pk, self.copy.pk, confirmation_token=uuid4(), hold_id=hold.pk)
        self.assertEqual(self.suggest(tab="holds", q=name), [])
        self.assertEqual(self.suggest(tab="loans", q=name), [name])
        self.assertEqual(self.suggest(tab="loans", q=self.title.title[:4]), [self.title.title])
        self.assertEqual(self.suggest(tab="loans", q=name, filter="overdue"), [])

    def test_book_and_copy_suggestions_return_results_when_searched(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.suggest(tab="books", q=""), [])
        for value in (self.title.title, self.title.author, self.copy.code):
            self.assertIn(value, self.suggest(tab="books", q=value[:-1]))
            results = self.client.get(self.url("staff-workspace"), {"tab": "books", "q": value})
            self.assertIn(self.title, list(results.context["page"]))
        self.assertEqual(self.suggest(tab="books", title=self.title.pk, q=self.copy.code), [self.copy.code])
        self.assertEqual(self.client.get(self.url("staff-suggestions"), {"tab": "books", "title": "x", "q": "a"}).status_code, 400)


class PeopleIdentityTests(CirculationTestCase):
    def setUp(self):
        User.objects.filter(pk=self.student.pk).update(
            username="48201937", first_name="Ana", last_name="Reid", email="ana@example.com")
        User.objects.filter(pk=self.staff.pk).update(username="30000001", first_name="Sam", last_name="Desk")
        self.student.refresh_from_db()
        self.staff.refresh_from_db()
        self.client.force_login(self.staff)
        self.workspace = self.url("staff-workspace")
        self.label = "Ana Reid (48201937)"

    def found(self, tab, query):
        return [row.student_id for row in self.client.get(self.workspace, {"tab": tab, "q": query}).context["page"]]

    def lend(self):
        hold = services.request_hold(self.student, self.title.pk, "M", request_token=uuid4())
        services.mark_hold_ready(self.staff, hold.pk, self.copy.pk)
        return services.checkout(self.staff, self.student.pk, self.copy.pk, confirmation_token=uuid4(), hold_id=hold.pk)

    def test_staff_search_finds_member_by_name_number_and_email(self):
        queries = ("ana", "Ana Reid", "48201937", "ANA@EXAMPLE.COM", self.label)
        hold = services.request_hold(self.student, self.title.pk, "M", request_token=uuid4())
        services.request_hold(self.other, self.title.pk, "M", request_token=uuid4())
        for query in queries:
            self.assertEqual(self.found("holds", query), [self.student.pk], query)
        services.mark_hold_ready(self.staff, hold.pk, self.copy.pk)
        services.checkout(self.staff, self.student.pk, self.copy.pk, confirmation_token=uuid4(), hold_id=hold.pk)
        for query in queries:
            self.assertEqual(self.found("loans", query), [self.student.pk], query)
        self.assertEqual(self.found("loans", "nobody"), [])

    def test_staff_search_finds_an_international_email_in_any_spelling(self):
        self.student.email = "ana@M\u00dcNICH.example"
        self.student.save()
        services.request_hold(self.student, self.title.pk, "M", request_token=uuid4())
        self.client.force_login(self.staff)
        for query in ("ana@M\u00dcNICH.example", "ana@xn--mnich-kva.example", "M\u00dcNICH"):
            with self.subTest(query=query):
                page = self.client.get(self.url("staff-workspace"), {"tab": "holds", "q": query}).context["page"]
                self.assertEqual(len(page), 1)

    def test_staff_suggestions_offer_name_and_number_but_not_email(self):
        def suggest(tab, query):
            response = self.client.get(self.url("staff-suggestions"), {"tab": tab, "q": query})
            self.assertNotIn("@", response.content.decode())
            return response.json()["suggestions"]

        expected = [{"title": self.label, "detail": "Member"}]
        services.request_hold(self.student, self.title.pk, "M", request_token=uuid4())
        for query in ("ana", "Reid", "4820", "ana@example.com", self.label):
            self.assertEqual(suggest("holds", query), expected, query)
        self.assertEqual(suggest("loans", "ana"), [])
        services.cancel_hold(self.student, BookHold.objects.get().pk)
        self.lend()
        self.assertEqual(suggest("loans", "ana reid"), expected)

    def test_suggestions_put_matching_names_first_and_keep_room_for_books(self):
        members = self.student.groups.get()
        for number in range(10):
            title = BookTitle.objects.create(catalogue_code=f"REI-{number}", title=f"Reid {number}", author="A", subject="S")
            person = User.objects.create_user(f"5000000{number}", first_name="Aaron", last_name=f"Mcreid{number}")
            person.groups.add(members)
            BookHold.objects.create(title=title, student=person, campus="M", requested_at=timezone.now(),
                                    request_token=uuid4())
        services.request_hold(self.student, self.title.pk, "M", request_token=uuid4())
        rows = self.client.get(self.url("staff-suggestions"), {"tab": "holds", "q": "reid"}).json()["suggestions"]
        self.assertEqual(rows[0], {"title": self.label, "detail": "Member"})
        self.assertEqual([row["detail"] for row in rows], ["Member"] + ["Book"] * 7)
        self.assertEqual(self.client.get(self.url("staff-suggestions"), {"tab": "holds", "q": "("}).json(), {"suggestions": []})

    def test_staff_screens_show_name_and_number(self):
        hold = services.request_hold(self.student, self.title.pk, "M", request_token=uuid4())
        self.assertContains(self.client.get(self.workspace, {"tab": "holds"}), self.label)
        ready_url = self.url("staff-ready", hold.pk)
        self.assertContains(self.client.get(ready_url), self.label)
        services.mark_hold_ready(self.staff, hold.pk, self.copy.pk)
        services.checkout(self.staff, self.student.pk, self.copy.pk, confirmation_token=uuid4(), hold_id=hold.pk)
        User.objects.filter(pk=self.student.pk).update(last_name='Reid" <b>')
        loans = self.client.get(self.workspace, {"tab": "loans"})
        self.assertContains(loans, "Ana Reid&quot; &lt;b&gt; (48201937)", count=3)  # row and both confirm dialogs
        self.assertNotContains(loans, "<b>")
        User.objects.filter(pk=self.student.pk).update(last_name="Reid")
        activity = self.client.get(self.workspace, {"tab": "books", "title": self.title.pk, "view": "activity"})
        self.assertContains(activity, "Recorded by Sam Desk (30000001)")
        self.assertContains(activity, f"Member {self.label}")

    def test_checkout_accepts_member_number_or_email(self):
        url = self.url("staff-checkout")
        for typed, copy in (("4820 1937", self.copy), ("ANA@example.com", self.sydney)):
            response = self.client.post(url, {"student": typed, "copy_code": copy.code, "confirmation_token": uuid4()},
                                        follow=True)
            self.assertContains(response, f"Checkout recorded for {self.label}. Match this name to photo ID before handing over the book.")
            self.assertTrue(BookLoan.objects.filter(copy=copy, student=self.student).exists())
        response = self.client.post(url, {"student": "nobody@example.com", "copy_code": "M-01",
                                          "confirmation_token": uuid4()})
        self.assertContains(response, "Select a valid member number or email and inventory code.", status_code=400)

    def test_checkout_from_ready_hold_prefills_member_number(self):
        hold = services.request_hold(self.student, self.title.pk, "M", request_token=uuid4())
        services.mark_hold_ready(self.staff, hold.pk, self.copy.pk)
        response = self.client.get(self.url("staff-checkout"), {"hold": hold.pk})
        self.assertEqual(response.context["form"]["student"].value(), "48201937")
        self.assertContains(response, "Member number or email")
        self.assertContains(response, "Check photo ID against the member&#x27;s name, then check the inventory code on the book.")

    def test_checkout_for_a_hold_names_the_member_before_confirming(self):
        hold = services.request_hold(self.student, self.title.pk, "M", request_token=uuid4())
        services.mark_hold_ready(self.staff, hold.pk, self.copy.pk)
        url = self.url("staff-checkout")
        named = f"Collecting: {self.label}. Check photo ID"
        self.assertContains(self.client.get(url, {"hold": hold.pk}), named)
        data = {"student": "nobody@example.com", "copy_code": "M-01", "confirmation_token": uuid4()}
        self.assertContains(self.client.post(url, {**data, "hold_id": hold.pk}), named, status_code=400)
        for bad in ("", "x", "0", "999999", "9" * 30):
            response = self.client.post(url, {**data, "hold_id": bad})
            self.assertNotContains(response, "Collecting:", status_code=400)
