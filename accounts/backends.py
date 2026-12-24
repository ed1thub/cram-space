from django.contrib.auth.backends import ModelBackend
from django.contrib.auth.models import User


class NumberOrEmailBackend(ModelBackend):
    """The username column holds the member number; members may type it or their email."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is not None:
            username = "".join(username.split())
            if "@" in username:
                found = User.objects.filter(email__iexact=username).values_list("username", flat=True)
                # An unknown value goes through unchanged, so Django still hashes the password.
                username = found.first() or username
        return super().authenticate(request, username=username, password=password, **kwargs)
