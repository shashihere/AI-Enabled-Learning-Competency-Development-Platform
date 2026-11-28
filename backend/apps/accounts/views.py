from django.contrib.auth import authenticate, get_user_model
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import Department, Designation, EmployeeProfile, Notification
from apps.accounts.permissions import IsAdmin

User = get_user_model()


class DepartmentSerializer(serializers.ModelSerializer):
    employee_count = serializers.IntegerField(source="employees.count", read_only=True)

    class Meta:
        model = Department
        fields = ["id", "name", "code", "description", "is_active", "employee_count", "created_at"]


class DesignationSerializer(serializers.ModelSerializer):
    employee_count = serializers.IntegerField(source="employees.count", read_only=True)

    class Meta:
        model = Designation
        fields = ["id", "title", "code", "grade_level", "description", "is_active", "employee_count", "created_at"]


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ["id", "notification_type", "title", "message", "link", "is_read", "created_at"]


class EmployeeProfileSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)
    designation_title = serializers.CharField(source="designation.title", read_only=True)

    class Meta:
        model = EmployeeProfile
        fields = ["department", "department_name", "designation", "designation_title", "location", "years_of_experience", "date_of_joining", "bio", "updated_at"]


class UserSerializer(serializers.ModelSerializer):
    profile = EmployeeProfileSerializer(read_only=True)

    class Meta:
        model = User
        fields = ["id", "username", "email", "first_name", "last_name", "role", "employee_code", "phone", "is_active", "date_joined", "profile"]
        read_only_fields = ["id", "date_joined"]


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=6)
    department = serializers.PrimaryKeyRelatedField(queryset=Department.objects.all(), required=False, allow_null=True, write_only=True)
    designation = serializers.PrimaryKeyRelatedField(queryset=Designation.objects.all(), required=False, allow_null=True, write_only=True)
    location = serializers.CharField(required=False, allow_blank=True, write_only=True)

    class Meta:
        model = User
        fields = ["username", "email", "password", "first_name", "last_name", "employee_code", "phone", "department", "designation", "location"]

    def create(self, validated_data):
        dept = validated_data.pop("department", None)
        desig = validated_data.pop("designation", None)
        loc = validated_data.pop("location", "")
        user = User.objects.create_user(password=validated_data.pop("password"), role=User.Role.EMPLOYEE, **validated_data)
        EmployeeProfile.objects.create(user=user, department=dept, designation=desig, location=loc)
        return user


def _auth_payload(user):
    refresh = RefreshToken.for_user(user)
    return {"user": UserSerializer(user).data, "access": str(refresh.access_token), "refresh": str(refresh)}


class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(_auth_payload(serializer.save()), status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        login_id = (request.data.get("username") or request.data.get("email") or "").strip()
        password = request.data.get("password") or ""
        user = authenticate(request, username=login_id, password=password)
        if user is None and "@" in login_id:
            matched = User.objects.filter(email__iexact=login_id).first()
            user = authenticate(request, username=matched.username, password=password) if matched else None
        if user is None:
            return Response({"detail": "Invalid credentials."}, status=status.HTTP_401_UNAUTHORIZED)
        if not user.is_active:
            return Response({"detail": "Account is deactivated."}, status=status.HTTP_403_FORBIDDEN)
        EmployeeProfile.objects.get_or_create(user=user)
        return Response(_auth_payload(user))


class ProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        EmployeeProfile.objects.get_or_create(user=request.user)
        return Response(UserSerializer(request.user).data)

    def patch(self, request):
        user = request.user
        for field in ("first_name", "last_name", "phone", "employee_code"):
            if field in request.data:
                setattr(user, field, request.data[field])
        user.save()

        profile, _ = EmployeeProfile.objects.get_or_create(user=user)
        for field in ("location", "years_of_experience", "date_of_joining", "bio"):
            if field in request.data:
                setattr(profile, field, request.data[field])
        if "department" in request.data:
            profile.department_id = request.data["department"] or None
        if "designation" in request.data:
            profile.designation_id = request.data["designation"] or None
        profile.save()
        return Response(UserSerializer(user).data)


class UserManagementViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdmin]
    serializer_class = UserSerializer
    queryset = User.objects.select_related("profile__department", "profile__designation").order_by("id")

    def get_queryset(self):
        role = self.request.query_params.get("role")
        return super().get_queryset().filter(role=role) if role else super().get_queryset()

    def update(self, request, *args, **kwargs):
        user = self.get_object()
        for field in ("role", "is_active", "first_name", "last_name", "employee_code"):
            if field in request.data:
                setattr(user, field, request.data[field])
        user.save()
        profile, _ = EmployeeProfile.objects.get_or_create(user=user)
        if "department" in request.data:
            profile.department_id = request.data["department"] or None
        if "designation" in request.data:
            profile.designation_id = request.data["designation"] or None
        profile.save()
        return Response(UserSerializer(user).data)

    @action(detail=True, methods=["post"])
    def toggle_active(self, request, pk=None):
        user = self.get_object()
        if user.id == request.user.id:
            return Response({"detail": "Cannot deactivate your own account."}, status=status.HTTP_400_BAD_REQUEST)
        user.is_active = not user.is_active
        user.save()
        return Response(UserSerializer(user).data)


class DepartmentViewSet(viewsets.ModelViewSet):
    queryset = Department.objects.all()
    serializer_class = DepartmentSerializer
    get_permissions = lambda self: [AllowAny()] if self.action in ("list", "retrieve") else [IsAdmin()]


class DesignationViewSet(viewsets.ModelViewSet):
    queryset = Designation.objects.all()
    serializer_class = DesignationSerializer
    get_permissions = lambda self: [AllowAny()] if self.action in ("list", "retrieve") else [IsAdmin()]


class NotificationViewSet(viewsets.ModelViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user)

    @action(detail=True, methods=["post"])
    def mark_read(self, request, pk=None):
        notif = self.get_object()
        notif.is_read = True
        notif.save()
        return Response(NotificationSerializer(notif).data)

    @action(detail=False, methods=["post"])
    def mark_all_read(self, request):
        return Response({"marked_read": self.get_queryset().filter(is_read=False).update(is_read=True)})
