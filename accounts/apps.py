from django.apps import AppConfig
from django.db.models.signals import pre_save

from .emails import canonical_email


def store_canonical_email(sender, instance, **kwargs):
    # The unique index compares stored text, so every save must store the same form.
    instance.email = canonical_email(instance.email or "")


class AccountsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'accounts'

    def ready(self):
        pre_save.connect(store_canonical_email, sender="auth.User", dispatch_uid="canonical_email")
