from django.contrib.auth.backends import ModelBackend

from .identity import member_number_for


class NumberOrEmailBackend(ModelBackend):
    """The username column holds the member number; members may type it or their email."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is not None:
            # An unknown value goes through unchanged, so Django still hashes the password.
            username = member_number_for(username)
        return super().authenticate(request, username=username, password=password, **kwargs)
