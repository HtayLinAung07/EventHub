from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from .models import Category, Event, Registration, User


class EventHubAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.organizer = User.objects.create_user(
            email="organizer@example.com", password="ComplexPass123!", full_name="Organizer"
        )
        self.attendee = User.objects.create_user(
            email="attendee@example.com", password="ComplexPass123!", full_name="Attendee"
        )
        self.web_dev = Category.objects.create(name="Web Development", slug="web-dev")
        self.design = Category.objects.create(name="Design", slug="design")
        self.start = timezone.now() + timedelta(days=10)
        self.event = Event.objects.create(
            title="Affordable Django Conference",
            description="API test event",
            category=self.design,
            organizer=self.organizer,
            location="Bangkok",
            starts_at=self.start,
            ends_at=self.start + timedelta(hours=3),
            price=Decimal("35.00"),
            max_capacity=1,
            is_active=True,
        )
        self.client.force_authenticate(self.organizer)

    def event_payload(self, **overrides):
        data = {
            "title": "New test event",
            "description": "Created by the API tests.",
            "category": self.web_dev.id,
            "location": "Bangkok",
            "starts_at": (self.start + timedelta(days=2)).isoformat(),
            "ends_at": (self.start + timedelta(days=2, hours=3)).isoformat(),
            "price": "75.00",
            "max_capacity": 3,
            "is_active": True,
        }
        data.update(overrides)
        return data

    def test_email_registration_and_login(self):
        response = self.client.post(
            "/api/auth/register/",
            {"email": "New.User@Example.com", "full_name": "New User", "password": "ComplexPass123!"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["email"], "new.user@example.com")
        self.assertTrue(response.data["token"])

        self.client.force_authenticate(user=None)
        login = self.client.post(
            "/api/auth/token/",
            {"email": "new.user@example.com", "password": "ComplexPass123!"},
            format="json",
        )
        self.assertEqual(login.status_code, status.HTTP_200_OK)
        self.assertTrue(login.data["token"])

    def test_event_crud_and_http_statuses(self):
        listed = self.client.get("/api/events/")
        self.assertEqual(listed.status_code, status.HTTP_200_OK)
        created = self.client.post("/api/events/", self.event_payload(), format="json")
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        event_id = created.data["id"]

        fetched = self.client.get(f"/api/events/{event_id}/")
        self.assertEqual(fetched.status_code, status.HTTP_200_OK)
        updated = self.client.put(
            f"/api/events/{event_id}/", self.event_payload(title="Updated test event"), format="json"
        )
        self.assertEqual(updated.status_code, status.HTTP_200_OK)
        self.assertEqual(updated.data["title"], "Updated test event")

        invalid = self.client.patch(f"/api/events/{event_id}/", {"price": "-1.00"}, format="json")
        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)
        missing = self.client.get("/api/events/99999999/")
        self.assertEqual(missing.status_code, status.HTTP_404_NOT_FOUND)
        deleted = self.client.delete(f"/api/events/{event_id}/")
        self.assertEqual(deleted.status_code, status.HTTP_204_NO_CONTENT)

    def test_registration_create_read_delete(self):
        created = self.client.post("/api/registrations/", {"event": self.event.id}, format="json")
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        registration_id = created.data["id"]

        fetched = self.client.get(f"/api/registrations/{registration_id}/")
        self.assertEqual(fetched.status_code, status.HTTP_200_OK)
        self.assertEqual(fetched.data["attendee"]["email"], self.organizer.email)

        deleted = self.client.delete(f"/api/registrations/{registration_id}/")
        self.assertEqual(deleted.status_code, status.HTTP_204_NO_CONTENT)

    def test_business_filters_and_over_capacity_expression(self):
        Registration.objects.create(event=self.event, attendee=self.attendee)
        second_attendee = User.objects.create_user(
            email="second@example.com", password="ComplexPass123!", full_name="Second Attendee"
        )
        Registration.objects.create(event=self.event, attendee=second_attendee)
        web_dev_event = Event.objects.create(
            title="Advanced Web Development",
            category=self.web_dev,
            organizer=self.organizer,
            location="Bangkok",
            starts_at=self.start + timedelta(days=1),
            ends_at=self.start + timedelta(days=1, hours=2),
            price=Decimal("120.00"),
            max_capacity=5,
            is_active=True,
        )
        low_or_web_dev = self.client.get("/api/events/low-cost-or-web-dev/")
        self.assertEqual(low_or_web_dev.status_code, status.HTTP_200_OK)
        self.assertEqual([row["id"] for row in low_or_web_dev.data], [self.event.id, web_dev_event.id])

        over_capacity = self.client.get("/api/events/over-capacity/")
        self.assertEqual(over_capacity.status_code, status.HTTP_200_OK)
        self.assertEqual([row["id"] for row in over_capacity.data], [self.event.id])
        self.assertGreater(over_capacity.data[0]["registered_attendee_count"], over_capacity.data[0]["max_capacity"])

    def test_active_event_list_uses_constant_query_count(self):
        for index in range(8):
            Event.objects.create(
                title=f"Conference {index}",
                category=self.design,
                organizer=self.organizer,
                location="Bangkok",
                starts_at=self.start + timedelta(days=index),
                ends_at=self.start + timedelta(days=index, hours=2),
                price=Decimal("20.00"),
                max_capacity=10,
                is_active=True,
            )
        with self.assertNumQueries(3):
            response = self.client.get("/api/events/")
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            self.assertEqual(len(response.data["results"]), 9)
