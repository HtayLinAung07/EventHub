from django.db.models import Count, Prefetch, Q
from rest_framework import permissions, status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from .models import Category, Event, Registration
from .permissions import IsCategoryReadOnlyOrStaff, IsOrganizerOrReadOnly
from .serializers import (
    CategorySerializer,
    EventSerializer,
    LoginTokenSerializer,
    RegisterAccountSerializer,
    RegistrationSerializer,
)


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def register_account(request):
    serializer = RegisterAccountSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    user = serializer.save()
    return Response(RegisterAccountSerializer(user).data, status=status.HTTP_201_CREATED)


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def obtain_email_token(request):
    from django.contrib.auth import authenticate

    serializer = LoginTokenSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    user = authenticate(
        request,
        username=serializer.validated_data["email"].strip().lower(),
        password=serializer.validated_data["password"],
    )
    if user is None:
        raise ValidationError({"detail": "Invalid email or password."})
    token, _ = Token.objects.get_or_create(user=user)
    return Response({"token": token.key}, status=status.HTTP_200_OK)


class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [IsCategoryReadOnlyOrStaff]


class EventViewSet(viewsets.ModelViewSet):
    serializer_class = EventSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly, IsOrganizerOrReadOnly]
    filterset_fields = {"category": ["exact"], "category__slug": ["exact"], "organizer": ["exact"]}

    def get_queryset(self):
        if self.action == "list":
            queryset = Event.objects.get_active_events_with_details()
        else:
            queryset = Event.objects.all().select_related("category", "organizer").annotate(
                registered_attendee_count=Count(
                    "registrations",
                    filter=Q(registrations__status=Registration.Status.CONFIRMED),
                    distinct=True,
                )
            ).prefetch_related(
                Prefetch(
                    "registrations",
                    queryset=Registration.objects.filter(status=Registration.Status.CONFIRMED).select_related("attendee"),
                    to_attr="prefetched_confirmed_registrations",
                )
            )
        price_min = self.request.query_params.get("price_min")
        price_max = self.request.query_params.get("price_max")
        if price_min:
            queryset = queryset.filter(price__gte=price_min)
        if price_max:
            queryset = queryset.filter(price__lte=price_max)
        return queryset

    def perform_create(self, serializer):
        serializer.save(organizer=self.request.user)

    @action(detail=False, methods=["get"], url_path="low-cost-or-web-dev", permission_classes=[permissions.AllowAny])
    def low_cost_or_web_dev(self, request):
        queryset = Event.objects.low_cost_or_web_dev().filter(is_active=True).select_related("category", "organizer").annotate(
            registered_attendee_count=Count(
                "registrations", filter=Q(registrations__status=Registration.Status.CONFIRMED), distinct=True
            )
        ).prefetch_related(
            Prefetch(
                "registrations",
                queryset=Registration.objects.filter(status=Registration.Status.CONFIRMED).select_related("attendee"),
                to_attr="prefetched_confirmed_registrations",
            )
        )
        return Response(self.get_serializer(queryset, many=True).data)

    @action(detail=False, methods=["get"], url_path="over-capacity", permission_classes=[permissions.AllowAny])
    def over_capacity(self, request):
        queryset = Event.objects.over_capacity().filter(is_active=True).select_related("category", "organizer").prefetch_related(
            Prefetch(
                "registrations",
                queryset=Registration.objects.filter(status=Registration.Status.CONFIRMED).select_related("attendee"),
                to_attr="prefetched_confirmed_registrations",
            )
        )
        return Response(self.get_serializer(queryset, many=True).data)


class RegistrationViewSet(viewsets.ModelViewSet):
    serializer_class = RegistrationSerializer
    http_method_names = ["get", "post", "delete", "head", "options"]
    filterset_fields = ["event", "status"]

    def get_queryset(self):
        queryset = Registration.objects.select_related("event", "attendee")
        if self.request.user.is_staff:
            return queryset
        return queryset.filter(attendee=self.request.user)

    def perform_create(self, serializer):
        serializer.save(attendee=self.request.user)
