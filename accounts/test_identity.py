from unittest.mock import patch

from django.contrib.auth.models import Group, User
from django.db import IntegrityError, transaction
from django.test import TestCase

from .emails import canonical_email
from .identity import create_account, new_member_number, person_label, person_match
from .models import MemberProfile


def account(**fields):
    user = User(**fields)
    user.set_password("FictionalTest!482")
    return user


class MemberNumberTests(TestCase):
    def test_number_has_eight_digits_and_no_leading_zero(self):
        for offset in (0, 89_999_999):
            with patch("secrets.randbelow", return_value=offset) as randbelow:
                self.assertRegex(new_member_number(), r"^[1-9][0-9]{7}$")
            randbelow.assert_called_once_with(90_000_000)

    def test_number_collision_is_retried(self):
        User.objects.create(username="10000001")
        with patch("secrets.randbelow", side_effect=[1, 2]):
            user = create_account(account(), "Member", address="1 Test St")

        self.assertEqual(user.username, "10000002")
        self.assertEqual(User.objects.count(), 2)


class CreateAccountTests(TestCase):
    def test_saves_user_with_one_group_and_a_profile(self):
        user = create_account(account(email="a@x.com"), "Member", address="1 Test St", phone="0400 000 000")

        user = User.objects.get(pk=user.pk)
        self.assertRegex(user.username, r"^[1-9][0-9]{7}$")
        self.assertTrue(user.check_password("FictionalTest!482"))
        self.assertEqual([group.name for group in user.groups.all()], ["Member"])
        self.assertEqual((user.profile.address, user.profile.phone), ("1 Test St", "0400 000 000"))

    def test_no_profile_without_an_address(self):
        create_account(account(), "Staff")

        self.assertFalse(MemberProfile.objects.exists())

    def test_failure_leaves_nothing_behind(self):
        with patch.object(MemberProfile.objects, "create", side_effect=IntegrityError):
            with self.assertRaises(IntegrityError):
                create_account(account(), "Member", address="1 Test St")

        self.assertFalse(User.objects.exists())
        self.assertFalse(Group.objects.exists())


class UniqueEmailTests(TestCase):
    def test_email_is_unique_ignoring_case(self):
        User.objects.create(username="one", email="A@x.com")
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create(username="two", email="a@X.com")

        User.objects.create(username="three", email="")
        User.objects.create(username="four", email="")
        self.assertEqual(User.objects.count(), 3)


class PersonTests(TestCase):
    def setUp(self):
        self.ana = User.objects.create(
            username="48201937", first_name="Ana", last_name="Reid", email="ana@x.com",
        )
        User.objects.create(username="55555555", first_name="Ben", last_name="Reid", email="ben@x.com")

    def found(self, query, prefix=""):
        return [user.username for user in User.objects.filter(person_match(prefix, query)).order_by("username")]

    def test_label(self):
        self.assertEqual(person_label(self.ana), "Ana Reid (48201937)")
        self.assertEqual(person_label(User(username="48201937")), "48201937")

    def test_every_word_must_match_some_field(self):
        for query in ("Ana Reid (48201937)", "ana reid", "4820", "ANA@X"):
            with self.subTest(query=query):
                self.assertEqual(self.found(query), ["48201937"])
        self.assertEqual(self.found("reid"), ["48201937", "55555555"])
        for query in ("Ana Smith", "(", "( )"):
            self.assertEqual(self.found(query), [], query)
        self.assertEqual(self.found(""), ["48201937", "55555555"])

    def test_prefix_follows_a_relation(self):
        group = Group.objects.create(name="Member")
        self.ana.groups.add(group)

        self.assertEqual(list(Group.objects.filter(person_match("user", "Ana Reid"))), [group])
        self.assertEqual(list(Group.objects.filter(person_match("user", "Ben"))), [])


class CanonicalEmailTests(TestCase):
    same = ("legacy@M\u00dcNICH.example", " Legacy@m\u00fcnich.EXAMPLE ", "legacy@mu\u0308nich.example",
            "legacy@xn--mnich-kva.example", "legacy@XN--MNICH-KVA.example")

    def test_every_spelling_has_one_form(self):
        for value in self.same:
            with self.subTest(value=value):
                self.assertEqual(canonical_email(value), "legacy@m\u00fcnich.example")
        # Unreadable or pointless xn-- labels stay as typed.
        for value in ("a@xn--\u00fc.example", "a@xn--99999999.example", "a@xn--abc-.example", "a@xn--.example", "", "nobody"):
            with self.subTest(value=value):
                self.assertEqual(canonical_email(value), value)
        # German sharp s is its own letter in a domain name.
        self.assertNotEqual(canonical_email("a@stra\u00dfe.example"), canonical_email("a@strasse.example"))

    def test_every_saved_account_stores_that_form(self):
        first = User.objects.create_user("one", email=self.same[0])
        self.assertEqual(User.objects.get(pk=first.pk).email, "legacy@m\u00fcnich.example")
        for number, value in enumerate(self.same):
            with self.subTest(value=value), self.assertRaises(IntegrityError), transaction.atomic():
                create_account(User(email=value, first_name=str(number)), "Member")
        self.assertEqual(User.objects.count(), 1)
