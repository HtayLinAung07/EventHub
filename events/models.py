from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.db.models import Count, F, Q


class UserManager(BaseUserManager):
    """Create accounts with normalized email addresses as their login ID."""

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
        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superusers must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superusers must have is_superuser=True.")
        return self.create_user(email, password, **extra_fields)


class User(AbstractUser):
    username = None
    email = models.EmailField(unique=True)
    full_name = models.CharField(max_length=160, blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []
    objects = UserManager()

    def __str__(self):
        return self.email


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    description = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name


class EventQuerySet(models.QuerySet):
    def active_with_details(self):
        """Load category, organizer, and confirmed attendee data in bounded queries."""
        from django.db.models import Prefetch

        confirmed = Registration.objects.filter(status=Registration.Status.CONFIRMED).select_related(
            "attendee"
        ).order_by("created_at")
        return (
            self.filter(is_active=True)
            .order_by("starts_at", "id")
            .select_related("category", "organizer")
            .prefetch_related(Prefetch("registrations", queryset=confirmed, to_attr="prefetched_confirmed_registrations"))
            .annotate(
                registered_attendee_count=Count(
                    "registrations",
                    filter=Q(registrations__status=Registration.Status.CONFIRMED),
                    distinct=True,
                )
            )
        )

    def low_cost_or_web_dev(self):
        return self.filter(Q(price__lt=50) | Q(category__slug="web-dev"))

    def over_capacity(self):
        return (
            self.annotate(
                registered_attendee_count=Count(
                    "registrations",
                    filter=Q(registrations__status=Registration.Status.CONFIRMED),
                    distinct=True,
                )
            )
            .filter(registered_attendee_count__gt=F("max_capacity"))
        )


class EventManager(models.Manager.from_queryset(EventQuerySet)):
    """Named manager entry point for the assignment's optimized active-event query."""

    def get_active_events_with_details(self):
        return self.active_with_details()


class Event(models.Model):
    title = models.CharField(max_length=180)
    description = models.TextField(blank=True)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="events")
    organizer = models.ForeignKey("events.User", on_delete=models.PROTECT, related_name="organized_events")
    location = models.CharField(max_length=180)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    price = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    max_capacity = models.PositiveIntegerField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = EventManager()

    class Meta:
        ordering = ["starts_at", "id"]
        indexes = [
            models.Index(fields=["is_active", "starts_at"], name="event_active_start_idx"),
            models.Index(fields=["category", "price"], name="event_category_price_idx"),
        ]

    def __str__(self):
        return self.title


class Registration(models.Model):
    class Status(models.TextChoices):
        CONFIRMED = "confirmed", "Confirmed"
        CANCELLED = "cancelled", "Cancelled"

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="registrations")
    attendee = models.ForeignKey("events.User", on_delete=models.CASCADE, related_name="registrations")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.CONFIRMED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(fields=["event", "attendee"], name="unique_event_attendee_registration")
        ]
        indexes = [models.Index(fields=["event", "status"], name="registration_event_status_idx")]

    def __str__(self):
        return f"{self.attendee.email} — {self.event.title}"
