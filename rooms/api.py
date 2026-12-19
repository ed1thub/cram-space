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

from .availability import search_slots, summarize_availability
from .forms import RoomSearchForm
from .library_policy import library_timezone


class StudentOnly(BasePermission):
    message = "Only Student accounts can view availability."

    def has_permission(self, request, view):
        return is_student(request.user)


class SlotAvailabilitySerializer(serializers.Serializer):
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
    room_type = serializers.CharField()
    capacity = serializers.IntegerField()
    counts = serializers.DictField(child=serializers.IntegerField())
    reserve_count = serializers.IntegerField()
    claim_count = serializers.IntegerField()
    eligible_actions = serializers.ListField(child=serializers.CharField())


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
        summary = summarize_availability(slots, form.cleaned_data["campus"])
        with timezone.override(library_timezone(form.cleaned_data["campus"])):
            return Response({"slots": SlotAvailabilitySerializer(summary, many=True).data})
