from rest_framework import serializers
from ..models import User, CompanyProfile, Waitlist
from django.contrib.auth.password_validation import validate_password


class CompanyProfileSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source='uuid', read_only=True)
    avatar = serializers.CharField(required=False, allow_blank=True, allow_null=True)

    class Meta:
        model = CompanyProfile
        fields = ['id', 'company_name', 'company_username', 'industry', 'avatar']
        read_only_fields = ['id']


class UserSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source='uuid', read_only=True)
    
    class Meta:
        model = User
        fields = [
            'id', 'email', 'first_name', 'last_name', 'phone', 'avatar',
            'is_active', 'date_joined', 'is_email_verified',
            'auth_method', 'google_id', 'role', 'in_industry_mode'
        ]
        read_only_fields = ['id', 'date_joined', 'is_email_verified', 'auth_method', 'google_id', 'role']
    
    def to_representation(self, instance):
        data = super().to_representation(instance)
        
        # Add computed fields
        data['google_user'] = bool(instance.google_id)
        data['has_password'] = instance.has_usable_password()
        data['profile_completed'] = bool(instance.first_name and instance.last_name)
        data['is_first_login'] = instance.last_login is None  # First login if never logged in before
        
        # Determine available login methods
        available_methods = []
        if instance.google_id:
            available_methods.append('google')
        if instance.has_usable_password():
            available_methods.append('email')
        data['can_login_with'] = available_methods
        
        return data


class AdminRegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    name = serializers.CharField(max_length=255)

    class Meta:
        model = User
        fields = ['email', 'phone', 'name', 'password']

    def validate(self, attrs):
        validate_password(attrs['password'])
        return attrs

    def create(self, validated_data):
        # Split name into first_name and last_name
        name = validated_data.pop('name')
        name_parts = name.strip().split(' ', 1)
        
        first_name = name_parts[0]
        last_name = name_parts[1] if len(name_parts) > 1 else ''
        
        # Create user without company
        user = User.objects.create_user(
            email=validated_data['email'],
            password=validated_data['password'],
            first_name=first_name,
            last_name=last_name,
            phone=validated_data.get('phone', ''),

            terms_accepted=True  
        )
        
        return user


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)


class GoogleAuthSerializer(serializers.Serializer):
    id_token = serializers.CharField()


class PhoneVerificationSerializer(serializers.Serializer):
    phone = serializers.CharField()
    code = serializers.CharField()


class UserProfileSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source='uuid', read_only=True)
    avatar = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    stripe_customer_id = serializers.SerializerMethodField()
    stripe_payment_method = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = [
            'id', 'email', 'phone', 'first_name', 'last_name', 'avatar',
            'phone_verified', 'is_email_verified', 'company', 'google_id', 'auth_method', 'role', 'in_industry_mode',
            'stripe_customer_id', 'stripe_payment_method'
        ]
        read_only_fields = ['id', 'email', 'google_id', 'auth_method', 'is_email_verified', 'phone_verified', 'role', 'company', 'stripe_customer_id', 'stripe_payment_method']
    
    def get_stripe_customer_id(self, obj):
        """Get stripe_customer_id from subscription"""
        if hasattr(obj, 'subscription') and obj.subscription:
            return obj.subscription.stripe_customer_id
        return None
    
    def get_stripe_payment_method(self, obj):
        """Get stripe_payment_method from subscription"""
        if hasattr(obj, 'subscription') and obj.subscription:
            return obj.subscription.stripe_payment_method
        return None


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField(required=False)
    phone = serializers.CharField(required=False)


class PasswordResetConfirmSerializer(serializers.Serializer):
    email = serializers.EmailField(required=False)
    phone = serializers.CharField(required=False)
    code = serializers.CharField()
    new_password = serializers.CharField(write_only=True, min_length=8)
    confirm_password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        if attrs['new_password'] != attrs['confirm_password']:
            raise serializers.ValidationError({"new_password": "Passwords do not match."})
        validate_password(attrs['new_password'])
        return attrs


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=8)
    confirm_password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        if attrs['new_password'] != attrs['confirm_password']:
            raise serializers.ValidationError({"new_password": "Passwords do not match."})
        validate_password(attrs['new_password'])
        return attrs


class EmailVerificationSerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.CharField()


class ResendEmailVerificationSerializer(serializers.Serializer):
    email = serializers.EmailField()


class CompanySetupSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source='uuid', read_only=True)
    avatar_url = serializers.CharField(required=False, allow_blank=True)

    class Meta:
        model = CompanyProfile
        fields = ['id', 'company_name', 'company_username', 'industry', 'avatar_url']
        read_only_fields = ['id']

    def create(self, validated_data):
        # Create company profile
        avatar_url = validated_data.pop('avatar_url', '')
        company = CompanyProfile.objects.create(
            **validated_data,
            avatar=avatar_url if avatar_url else None
        )
        
        # Associate with user
        user = self.context['request'].user
        user.company = company
        user.save()
        
        return company


class WaitlistSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source='uuid', read_only=True)

    class Meta:
        model = Waitlist
        fields = ['id', 'name', 'email', 'industry', 'early_access']
        read_only_fields = ['id']

    def validate_email(self, value):
        """Check if email is already in waitlist"""
        if Waitlist.objects.filter(email=value, is_active=True).exists():
            raise serializers.ValidationError("This email is already on our waitlist.")
        return value


class FetchUserByEmailSerializer(serializers.Serializer):
    email = serializers.EmailField(help_text="Email address of the user to fetch")
