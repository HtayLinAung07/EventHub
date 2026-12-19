from django.contrib.auth import get_user_model
from rest_framework import serializers
from rest_framework.authtoken.models import Token

from .models import Category, Event, Registration

User = get_user_model()


class PublicUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "full_name"]


class RegistrationSerializer(serializers.ModelSerializer):
    attendee = PublicUserSerializer(read_only=True)
    event_title = serializers.CharField(source="event.title", read_only=True)

    class Meta:
        model = Registration
        fields = ["id", "event", "event_title", "attendee", "status", "created_at"]
        read_only_fields = ["id", "attendee", "status", "created_at"]

    def validate_event(self, event):
        if not event.is_active:
            raise serializers.ValidationError("This event is not accepting registrations.")
        existing = Registration.objects.filter(
            event=event, attendee=self.context["request"].user, status=Registration.Status.CONFIRMED
        ).exists()
        if existing:
            raise serializers.ValidationError("You are already registered for this event.")
        count = event.registrations.filter(status=Registration.Status.CONFIRMED).count()
        if count >= event.max_capacity:
            raise serializers.ValidationError("This event has reached its capacity.")
        return event


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "slug", "description"]


class EventSerializer(serializers.ModelSerializer):
    category_details = CategorySerializer(source="category", read_only=True)
    organizer = PublicUserSerializer(read_only=True)
    registered_attendee_count = serializers.IntegerField(read_only=True)
    attendees = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = [
            "id", "title", "description", "category", "category_details", "organizer",
            "location", "starts_at", "ends_at", "price", "max_capacity", "is_active",
            "registered_attendee_count", "attendees", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "organizer", "registered_attendee_count", "attendees", "created_at", "updated_at"]

    def get_attendees(self, event):
        registrations = getattr(event, "prefetched_confirmed_registrations", None)
        if registrations is None:
            registrations = event.registrations.filter(status=Registration.Status.CONFIRMED).select_related("attendee")
        return PublicUserSerializer([registration.attendee for registration in registrations], many=True).data

    def validate(self, attrs):
        starts_at = attrs.get("starts_at", getattr(self.instance, "starts_at", None))
        ends_at = attrs.get("ends_at", getattr(self.instance, "ends_at", None))
        if starts_at and ends_at and ends_at <= starts_at:
            raise serializers.ValidationError({"ends_at": "End time must be after start time."})
        price = attrs.get("price", getattr(self.instance, "price", 0))
        if price < 0:
            raise serializers.ValidationError({"price": "Price cannot be negative."})
        return attrs


class RegisterAccountSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8, style={"input_type": "password"})
    token = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = ["id", "email", "full_name", "password", "token"]
        read_only_fields = ["id", "token"]

    def validate_email(self, value):
        return value.strip().lower()

    def create(self, validated_data):
        password = validated_data.pop("password")
        user = User.objects.create_user(password=password, **validated_data)
        user.token = Token.objects.create(user=user).key
        return user


class LoginTokenSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, style={"input_type": "password"})
