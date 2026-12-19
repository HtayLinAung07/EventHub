from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from events.models import Category, Event, User


class Command(BaseCommand):
    help = "Create a web-dev category and sample events for local API exploration."

    def handle(self, *args, **options):
        python_category, _ = Category.objects.get_or_create(
            slug="python", defaults={"name": "Python Development", "description": "Python application engineering."}
        )
        web_category, _ = Category.objects.get_or_create(
            slug="web-dev", defaults={"name": "Web Development", "description": "Web application engineering."}
        )
        organizer = User.objects.filter(is_staff=True).order_by("id").first()
        if organizer is None:
            organizer, created = User.objects.get_or_create(
                email="organizer@example.com",
                defaults={"full_name": "EventHub Organizer", "is_active": True},
            )
            if created:
                organizer.set_unusable_password()
                organizer.save(update_fields=["password"])

        starts = timezone.now() + timedelta(days=30)
        Event.objects.get_or_create(
            title="Django REST API Workshop",
            defaults={
                "description": "Build a practical REST API with Django and DRF.",
                "category": python_category,
                "organizer": organizer,
                "location": "Bangkok",
                "starts_at": starts,
                "ends_at": starts + timedelta(hours=3),
                "price": Decimal("35.00"),
                "max_capacity": 80,
                "is_active": True,
            },
        )
        advanced_start = starts + timedelta(days=7)
        Event.objects.get_or_create(
            title="Advanced Web Development Summit",
            defaults={
                "description": "Architecture and performance strategies for modern web platforms.",
                "category": web_category,
                "organizer": organizer,
                "location": "Bangkok",
                "starts_at": advanced_start,
                "ends_at": advanced_start + timedelta(hours=4),
                "price": Decimal("120.00"),
                "max_capacity": 120,
                "is_active": True,
            },
        )
        self.stdout.write(self.style.SUCCESS("Demo category and event are ready."))
