"""
User serializers for authentication, registration, profile management.
"""
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from apps.core.validators import (
    ALLOWED_IMAGE_EXTENSIONS,
    MAX_PROFILE_IMAGE_BYTES,
    StrictFieldsMixin,
    validate_uploaded_file,
)

User = get_user_model()


class CustomTokenObtainPairSerializer(StrictFieldsMixin, TokenObtainPairSerializer):
    """Custom JWT token that includes user role and name in claims."""
    remember_me = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        # Allow login via Email OR Teacher ID OR Student ID
        username_value = attrs.get(User.USERNAME_FIELD)
        
        if username_value:
            cleaned_username = username_value.strip()
            
            # Check if username_value is a 5-digit Teacher ID
            if cleaned_username.isdigit() and len(cleaned_username) == 5:
                try:
                    # If a user with this teacher_id exists, switch to email auth
                    user = User.objects.get(teacher_id=cleaned_username)
                    attrs[User.USERNAME_FIELD] = user.email
                except User.DoesNotExist:
                    pass # Let standard validation fail naturally
            
            # Check if username_value is an 8-digit Student ID
            elif cleaned_username.isdigit() and len(cleaned_username) == 8:
                try:
                    # If a user with this student_id exists, switch to email auth
                    user = User.objects.get(student_id=cleaned_username)
                    attrs[User.USERNAME_FIELD] = user.email
                except User.DoesNotExist:
                    pass # Let standard validation fail naturally

        data = super().validate(attrs)
        user = self.user

        # Handle Remember Me - Set token lifetime to 3 days if checked
        remember_me = attrs.get('remember_me', False)
        if remember_me:
            from datetime import timedelta
            from rest_framework_simplejwt.tokens import RefreshToken
            
            # Generate new tokens with longer lifetime
            refresh = RefreshToken.for_user(user)
            refresh.set_exp(lifetime=timedelta(days=3))
            
            data['refresh'] = str(refresh)
            data['access'] = str(refresh.access_token)

        # Add custom claims
        from apps.payments.entitlements import get_user_entitlements

        data['user'] = {
            'id': str(user.id),
            'email': user.email,
            'name': user.name,
            'role': user.role,
            'bio': user.bio,
            'phone_number': user.phone_number,
            'profile_image': user.profile_image_url,
            'is_email_verified': user.is_email_verified,
            'is_phone_verified': user.is_phone_verified,
            'teacher_id': user.teacher_id,
            'student_id': user.student_id,
            'profile_avatar': user.profile_avatar,
            'grade_level': user.grade_level,
            'entitlements': get_user_entitlements(user),
        }
        return data

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token['role'] = user.role
        token['name'] = user.name
        token['email'] = user.email
        if user.teacher_id:
            token['teacher_id'] = user.teacher_id
        if user.student_id:
            token['student_id'] = user.student_id
        return token


class RegisterSerializer(StrictFieldsMixin, serializers.ModelSerializer):
    """Handles user registration with password validation."""
    password = serializers.CharField(
        write_only=True, required=True, max_length=128, validators=[validate_password],
        style={'input_type': 'password'}
    )
    password_confirm = serializers.CharField(
        write_only=True, required=True, max_length=128,
        style={'input_type': 'password'}
    )
    name = serializers.CharField(required=True, min_length=2, max_length=150)
    email = serializers.EmailField(required=True, max_length=254)

    class Meta:
        model = User
        fields = ['email', 'name', 'password', 'password_confirm', 'role']

    def validate_email(self, value):
        if User.objects.filter(email=value.lower()).exists():
            raise serializers.ValidationError('A user with this email already exists.')
        return value.lower()

    def validate(self, attrs):
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError({'password_confirm': 'Passwords do not match.'})
        if attrs.get('role') not in ['student', 'teacher']:
            raise serializers.ValidationError({'role': 'Role must be either student or teacher.'})
        return attrs

    def create(self, validated_data):
        validated_data.pop('password_confirm')
        user = User.objects.create_user(**validated_data)
        return user


class UserProfileSerializer(StrictFieldsMixin, serializers.ModelSerializer):
    """Full user profile serializer."""
    profile_image_url = serializers.ReadOnlyField()
    entitlements = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'id', 'email', 'name', 'role', 'bio', 'phone_number',
            'profile_image', 'profile_image_url', 'teacher_id', 'student_id', 'profile_avatar',
            'grade_level', 'is_email_verified', 'is_phone_verified', 'entitlements', 'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'email', 'role', 'teacher_id', 'student_id', 'grade_level', 'is_email_verified', 'is_phone_verified', 'entitlements', 'created_at', 'updated_at']

    def get_entitlements(self, obj):
        from apps.payments.entitlements import get_user_entitlements
        return get_user_entitlements(obj)


class UserUpdateSerializer(StrictFieldsMixin, serializers.ModelSerializer):
    """Serializer for updating user profile."""
    bio = serializers.CharField(required=False, allow_blank=True, max_length=1000)
    phone_number = serializers.RegexField(
        regex=r'^\+?[0-9\s\-]{7,20}$',
        required=False,
        allow_blank=True,
        error_messages={'invalid': 'Enter a valid phone number.'},
    )
    profile_avatar = serializers.CharField(required=False, allow_blank=True, max_length=500)

    class Meta:
        model = User
        fields = ['name', 'bio', 'phone_number', 'profile_image', 'profile_avatar']

    def validate_profile_image(self, value):
        if not value:
            return value
        return validate_uploaded_file(
            value,
            ALLOWED_IMAGE_EXTENSIONS,
            MAX_PROFILE_IMAGE_BYTES,
            kind='image',
            label='profile image',
        )

    def validate_name(self, value):
        if len(value.strip()) < 2:
            raise serializers.ValidationError('Name must be at least 2 characters.')
        return value.strip()


class ChangePasswordSerializer(StrictFieldsMixin, serializers.Serializer):
    """Serializer for password change."""
    old_password = serializers.CharField(required=True, max_length=128, style={'input_type': 'password'})
    new_password = serializers.CharField(
        required=True, max_length=128, validators=[validate_password],
        style={'input_type': 'password'}
    )
    new_password_confirm = serializers.CharField(required=True, max_length=128, style={'input_type': 'password'})

    def validate(self, attrs):
        if attrs['new_password'] != attrs['new_password_confirm']:
            raise serializers.ValidationError({'new_password_confirm': 'Passwords do not match.'})
        return attrs

    def validate_old_password(self, value):
        user = self.context['request'].user
        if not user.check_password(value):
            raise serializers.ValidationError('Current password is incorrect.')
        return value


class UserListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for user lists."""
    class Meta:
        model = User
        fields = ['id', 'name', 'email', 'role', 'profile_image_url']
        read_only_fields = fields


class FCMTokenSerializer(StrictFieldsMixin, serializers.Serializer):
    """Serializer for updating FCM push notification token."""
    fcm_token = serializers.CharField(required=True, min_length=1, max_length=255)


class PhoneOTPVerifySerializer(StrictFieldsMixin, serializers.Serializer):
    """Serializer to verify phone OTP."""
    otp_code = serializers.RegexField(regex=r'^\d{4,6}$', required=True, error_messages={'invalid': 'OTP must be 4 to 6 digits.'})


class PhoneOTPRequestSerializer(StrictFieldsMixin, serializers.Serializer):
    phone_number = serializers.RegexField(
        regex=r'^\+?[0-9]{7,15}$',
        required=False,
        allow_blank=True,
        error_messages={'invalid': 'Enter a valid phone number.'},
    )


class LogoutSerializer(StrictFieldsMixin, serializers.Serializer):
    refresh = serializers.CharField(required=False, allow_blank=True, max_length=2048)


class ForgotPasswordRequestSerializer(StrictFieldsMixin, serializers.Serializer):
    identifier = serializers.CharField(required=True, min_length=3, max_length=254)


class ForgotPasswordVerifySerializer(StrictFieldsMixin, serializers.Serializer):
    identifier = serializers.CharField(required=True, min_length=3, max_length=254)
    otp_code = serializers.RegexField(regex=r'^\d{4}$', required=True, error_messages={'invalid': 'OTP code must be exactly 4 digits.'})
    new_password = serializers.CharField(required=True, min_length=8, max_length=128)
