from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models


class UserManager(BaseUserManager):
    """Create users using email as the only login identifier."""

    use_in_migrations = True

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("An email address is required.")
        email = self.normalize_email(email).strip().lower()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        if not extra_fields.get("is_staff"):
            raise ValueError("A superuser must have is_staff=True.")
        if not extra_fields.get("is_superuser"):
            raise ValueError("A superuser must have is_superuser=True.")
        return self.create_user(email, password, **extra_fields)


class User(AbstractUser):
    CURRENCY_CHOICES = [
        ("INR", "Indian Rupee (INR)"),
        ("USD", "US Dollar (USD)"),
        ("EUR", "Euro (EUR)"),
        ("GBP", "British Pound (GBP)"),
        ("CAD", "Canadian Dollar (CAD)"),
        ("AUD", "Australian Dollar (AUD)"),
        ("JPY", "Japanese Yen (JPY)"),
    ]

    username = None
    email = models.EmailField("email address", unique=True)
    currency = models.CharField(max_length=3, choices=CURRENCY_CHOICES, default="INR")

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    def __str__(self):
        return self.email
