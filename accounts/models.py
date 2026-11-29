from django.conf import settings
from django.db import models


class DirectoryUser(models.Model):
    """Person recorded at sign-in. Postgres row-level security hides other domains."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="directory_user",
    )
    keycloak_sub = models.CharField(max_length=255, unique=True)
    first_name = models.CharField(max_length=150, blank=True)
    last_name = models.CharField(max_length=150, blank=True)
    email = models.EmailField()
    domain = models.CharField(max_length=255, db_index=True)
    first_login_at = models.DateTimeField()

    class Meta:
        db_table = "accounts_directory_user"

    def __str__(self):
        return self.email


class LoginEvent(models.Model):
    """One row for every successful sign-in. Isolated by the email domain."""

    directory_user = models.ForeignKey(
        DirectoryUser,
        on_delete=models.CASCADE,
        related_name="login_events",
    )
    first_name = models.CharField(max_length=150, blank=True)
    last_name = models.CharField(max_length=150, blank=True)
    email = models.EmailField()
    domain = models.CharField(max_length=255, db_index=True)
    logged_in_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accounts_login_event"
        ordering = ["-logged_in_at"]

    def __str__(self):
        return f"{self.email} at {self.logged_in_at:%Y-%m-%d %H:%M:%S}"
