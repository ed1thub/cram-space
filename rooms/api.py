from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework import serializers, status
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import BasePermission
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.roles import is_student

from .availability import AVAILABLE, CLAIMABLE, search_slots
from .forms import RoomSearchForm
from .library_policy import library_timezone


class StudentOnly(BasePermission):
    message = "Only Student accounts can view availability."

    def has_permission(self, request, view):
        return is_student(request.user)


class RoomSummarySerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    location = serializers.CharField()
    capacity = serializers.IntegerField()


class SlotAvailabilitySerializer(serializers.Serializer):
    id = serializers.IntegerField()
    room = RoomSummarySerializer()
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
    availability = serializers.CharField()
    eligible_actions = serializers.SerializerMethodField()

    def get_eligible_actions(self, slot):
        if slot.availability == CLAIMABLE:
            return ["claim"]
        return ["reserve"] if slot.availability == AVAILABLE else []


@method_decorator(never_cache, name="dispatch")
class AvailabilityView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [StudentOnly]
    renderer_classes = [JSONRenderer]

    def get(self, request):
        form = RoomSearchForm(request.query_params)
        if not form.is_valid():
            return Response(
                {"errors": form.errors.get_json_data()},
                status=status.HTTP_400_BAD_REQUEST,
            )

        slots = search_slots(**form.cleaned_data, student=request.user)
        with timezone.override(library_timezone(form.cleaned_data["campus"])):
            return Response({"slots": SlotAvailabilitySerializer(slots, many=True).data})
