import re

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from .models import User, UserRole

# Accepts +91 98765 43210, 9876543210, or 987-654-3210 (10 to 15 digits)
PHONE_PATTERN = re.compile(r"^\+?[0-9\s-]{10,15}$")


class UserSerializer(serializers.ModelSerializer):
    """Safe, read-only representation of a user. Never includes the password."""

    class Meta:
        model = User
        fields = [
            "id",
            "full_name",
            "email",
            "phone",
            "address",
            "role",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class RegisterSerializer(serializers.ModelSerializer):
    """
    Public customer registration.
    The role field is intentionally NOT listed, so clients cannot choose their role.
    """

    password = serializers.CharField(write_only=True, trim_whitespace=False)
    confirm_password = serializers.CharField(write_only=True, trim_whitespace=False)

    class Meta:
        model = User
        fields = ["full_name", "email", "phone", "address", "password", "confirm_password"]
        extra_kwargs = {
            "phone": {"required": True, "allow_blank": False},
            "address": {"required": True, "allow_blank": False},
        }

    def validate_full_name(self, value):
        value = value.strip()
        if len(value) < 3:
            raise serializers.ValidationError("Enter your full name (at least 3 characters).")
        return value

    def validate_email(self, value):
        return value.strip().lower()

    def validate_phone(self, value):
        if not PHONE_PATTERN.match(value):
            raise serializers.ValidationError("Enter a valid phone number (10 to 15 digits).")
        return value

    def validate(self, attrs):
        if attrs["password"] != attrs["confirm_password"]:
            raise serializers.ValidationError(
                {"confirm_password": "Passwords do not match."}
            )

        # A temporary User object lets Django compare the password with the user's name and email
        candidate = User(email=attrs.get("email", ""), full_name=attrs.get("full_name", ""))
        try:
            validate_password(attrs["password"], user=candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)})

        return attrs

    def create(self, validated_data):
        validated_data.pop("confirm_password", None)
        password = validated_data.pop("password")
        return User.objects.create_user(
            password=password,
            role=UserRole.CUSTOMER,  # always a customer, regardless of input
            **validated_data,
        )


class LoginSerializer(TokenObtainPairSerializer):
    """
    Login with email and password.
    The access and refresh tokens include the user's role and name,
    and the response also contains the user's profile.
    """

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["role"] = user.role
        token["full_name"] = user.full_name
        return token

    def validate(self, attrs):
        data = super().validate(attrs)  # checks credentials and creates the tokens
        data["user"] = UserSerializer(self.user).data
        return data


class LogoutSerializer(serializers.Serializer):
    """Blacklists the refresh token so it can't be used again."""

    refresh = serializers.CharField(write_only=True)

    def validate(self, attrs):
        try:
            self.token = RefreshToken(attrs["refresh"])
        except TokenError:
            raise serializers.ValidationError({"refresh": "Invalid or expired refresh token."})

        # A user may only log out their own session
        if str(self.token.get("user_id")) != str(self.context["request"].user.pk):
            raise serializers.ValidationError(
                {"refresh": "This refresh token does not belong to you."}
            )
        return attrs

    def save(self, **kwargs):
        self.token.blacklist()
        return self.token
    
class ProfileUpdateSerializer(serializers.ModelSerializer):
    """Fields a customer may change on their own profile."""

    class Meta:
        model = User
        fields = ["full_name", "phone", "address"]

    def validate_full_name(self, value):
        value = value.strip()
        if len(value) < 3:
            raise serializers.ValidationError("Enter your full name (at least 3 characters).")
        return value

    def validate_phone(self, value):
        if value and not PHONE_PATTERN.match(value):
            raise serializers.ValidationError("Enter a valid phone number (10 to 15 digits).")
        return value    