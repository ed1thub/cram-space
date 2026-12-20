from django.template.loader import render_to_string
from django.test import SimpleTestCase


class ReUIComponentTests(SimpleTestCase):
    def test_reui_badge_variants_escape_labels(self):
        rendered = render_to_string("components/reui/badge.html", {
            "state": "reserved", "label": "<script>alert(1)</script>",
        })
        self.assertIn('data-slot="badge"', rendered)
        self.assertIn('data-status="reserved"', rendered)
        self.assertIn("bg-warning/10", rendered)
        self.assertIn("&lt;script&gt;", rendered)
        self.assertNotIn("<script>", rendered)

    def test_reui_alert_escapes_messages(self):
        for tone, role in (("success", "status"), ("destructive", "alert")):
            with self.subTest(tone=tone):
                rendered = render_to_string("components/reui/alert.html", {
                    "tone": tone, "message": "<script>alert(1)</script>",
                })
                self.assertIn('data-slot="alert"', rendered)
                self.assertIn(f'role="{role}"', rendered)
                self.assertIn("&lt;script&gt;", rendered)
                self.assertNotIn("<script>", rendered)

    def test_frame_partials_keep_the_component_structure(self):
        start = render_to_string("components/reui/frame_start.html")
        end = render_to_string("components/reui/frame_end.html")
        self.assertIn('data-slot="frame"', start)
        self.assertIn('data-slot="frame-panel"', start)
        self.assertEqual(end.strip(), "</div></div>")
