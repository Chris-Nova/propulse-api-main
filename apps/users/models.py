from django.db import models
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin, BaseUserManager
from django.utils import timezone
import uuid
import random
import string
from datetime import timedelta

# Create your models here.

class CompanyProfile(models.Model):
    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    company_name = models.CharField(max_length=255)
    company_username = models.CharField(max_length=100, unique=True)
    industry = models.CharField(max_length=100)
    avatar = models.TextField(blank=True, null=True, help_text="Company avatar image URL")

    def __str__(self):
        return self.company_name


class PasswordResetOTP(models.Model):
    user = models.OneToOneField('User', on_delete=models.CASCADE)
    code = models.CharField(max_length=6)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    used = models.BooleanField(default=False)
    attempts = models.IntegerField(default=0)
    max_attempts = models.IntegerField(default=3)
    
    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Password Reset OTP for {self.user.email} - {'Used' if self.used else 'Active'}"
    
    def is_expired(self):
        return timezone.now() > self.expires_at
    
    def is_valid(self):
        return not self.used and not self.is_expired() and self.attempts < self.max_attempts
    
    @classmethod
    def generate_otp(cls, user, expiration_minutes=10):
        """Generate a new password reset OTP for user"""
        try:
            # Generate 6-digit OTP
            code = ''.join(random.choices(string.digits, k=6))
            
            # Update or create the OTP for this user
            otp, created = cls.objects.update_or_create(
                user=user,
                defaults={
                    'code': code,
                    'expires_at': timezone.now() + timedelta(minutes=expiration_minutes),
                    'used': False,
                    'attempts': 0
                }
            )
            
            return otp
        except Exception as e:
            print(f"Error generating OTP: {str(e)}")
            raise

    @classmethod
    def verify_otp(cls, user, code):
        """Verify OTP and mark as used if valid"""
        try:
            # Try to get the OTP for this user
            try:
                otp = cls.objects.get(user=user)
            except cls.DoesNotExist:
                return False, "Invalid OTP"
            
            # Check if the OTP code matches
            if otp.code != code:
                # Increment attempts
                otp.attempts += 1
                otp.save()
                
                if otp.attempts >= otp.max_attempts:
                    return False, "Too many attempts. Please request a new OTP"
                return False, f"Invalid OTP. {otp.max_attempts - otp.attempts} attempts remaining"
            
            # Check if OTP is already used
            if otp.used:
                return False, "OTP has already been used"
            
            # Check if OTP is expired
            if otp.is_expired():
                return False, "OTP has expired"
            
            # If we get here, the OTP is valid
            otp.used = True
            otp.save()
            return True, "OTP verified successfully"
                
        except Exception as e:
            print(f"Error verifying OTP: {str(e)}")
            raise


class Waitlist(models.Model):
    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    name = models.CharField(max_length=255)
    email = models.EmailField(unique=True)
    industry = models.CharField(max_length=100)
    early_access = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Waitlist Entry'
        verbose_name_plural = 'Waitlist Entries'

    def __str__(self):
        return f"Waitlist Entry: {self.name} ({self.email})"

    def get_company_name(self):
        """Get company name from the name field"""
        return self.name


class EmailVerificationOTP(models.Model):
    user = models.OneToOneField('User', on_delete=models.CASCADE)
    code = models.CharField(max_length=6)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    used = models.BooleanField(default=False)
    attempts = models.IntegerField(default=0)
    max_attempts = models.IntegerField(default=3)
    
    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Email Verification OTP for {self.user.email} - {'Used' if self.used else 'Active'}"
    
    def is_expired(self):
        return timezone.now() > self.expires_at
    
    def is_valid(self):
        return not self.used and not self.is_expired() and self.attempts < self.max_attempts
    
    @classmethod
    def generate_otp(cls, user, expiration_minutes=10):
        """Generate a new email verification OTP for user"""
        try:
            # Generate 6-digit OTP
            code = ''.join(random.choices(string.digits, k=6))
            
            # Update or create the OTP for this user
            otp, created = cls.objects.update_or_create(
                user=user,
                defaults={
                    'code': code,
                    'expires_at': timezone.now() + timedelta(minutes=expiration_minutes),
                    'used': False,
                    'attempts': 0
                }
            )
            
            return otp
        except Exception as e:
            print(f"Error generating email verification OTP: {str(e)}")
            raise

    @classmethod
    def verify_otp(cls, user, code):
        """Verify OTP and mark as used if valid"""
        try:
            # Try to get the OTP for this user
            try:
                otp = cls.objects.get(user=user)
            except cls.DoesNotExist:
                return False, "Invalid OTP"
            
            # Check if the OTP code matches
            if otp.code != code:
                # Increment attempts
                otp.attempts += 1
                otp.save()
                
                if otp.attempts >= otp.max_attempts:
                    return False, "Too many attempts. Please request a new OTP"
                return False, f"Invalid OTP. {otp.max_attempts - otp.attempts} attempts remaining"
            
            # Check if OTP is already used
            if otp.used:
                return False, "OTP has already been used"
            
            # Check if OTP is expired
            if otp.is_expired():
                return False, "OTP has expired"
            
            # If we get here, the OTP is valid
            otp.used = True
            otp.save()
            return True, "OTP verified successfully"
                
        except Exception as e:
            print(f"Error verifying email verification OTP: {str(e)}")
            return False, "Invalid OTP"


class UserCompanyMembership(models.Model):
    """Model to handle multiple company memberships per user"""
    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    user = models.ForeignKey('User', on_delete=models.CASCADE, related_name='company_memberships')
    company = models.ForeignKey(CompanyProfile, on_delete=models.CASCADE, related_name='user_memberships')
    role = models.CharField(max_length=20, choices=[
        ('admin', 'Admin'),
        ('client', 'Client'),
    ], default='client')
    is_active = models.BooleanField(default=True)
    joined_at = models.DateTimeField(auto_now_add=True)
    invited_by = models.ForeignKey('User', on_delete=models.SET_NULL, null=True, blank=True, related_name='invitations_sent')
    
    class Meta:
        unique_together = ['user', 'company']
        ordering = ['-joined_at']
        verbose_name = 'User Company Membership'
        verbose_name_plural = 'User Company Memberships'
    
    def __str__(self):
        return f"{self.user.email} - {self.company.company_name} ({self.role})"


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError('The Email field must be set')
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    AUTH_METHODS = [
        ('email', 'Email/Password'),
        ('google', 'Google'),
    ]
    
    ROLE_CHOICES = [
        ('admin', 'Admin'),
        ('collaborator', 'Collaborator'),
        ('client', 'Client'),
    ]
    
    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=20, blank=True, null=True)
    first_name = models.CharField(max_length=50)
    last_name = models.CharField(max_length=50)
    company = models.ForeignKey(CompanyProfile, on_delete=models.CASCADE, null=True, blank=True)  
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='admin', help_text="User signup role: admin, collaborator, or client")
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)
    last_login = models.DateTimeField(blank=True, null=True)
    terms_accepted = models.BooleanField(default=False)
    phone_verified = models.BooleanField(default=False)
    google_id = models.CharField(max_length=255, blank=True, null=True, unique=True)
    is_email_verified = models.BooleanField(default=False)
    was_invited = models.BooleanField(default=False)  
    invite_password_changed = models.BooleanField(default=False) 
    auth_method = models.CharField(max_length=20, choices=AUTH_METHODS, default='email')
    avatar = models.TextField(blank=True, null=True, help_text="Avatar image URL")
    in_industry_mode = models.BooleanField(default=False, help_text="Company mode toggle - can only be enabled by users with active subscription (including trial)")

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['first_name', 'last_name']

    objects = UserManager()

    class Meta:
        db_table = 'auth_user'

    def __str__(self):
        return self.email

    def get_full_name(self):
        return f"{self.first_name} {self.last_name}"

    def get_companies(self):
        """Get all companies this user belongs to (including primary company)"""
        companies = []
        if self.company:  # Primary company
            companies.append(self.company)
        
        # Additional companies through memberships
        additional_companies = [membership.company for membership in self.company_memberships.filter(is_active=True)]
        companies.extend(additional_companies)
        
        return list(set(companies))  # Remove duplicates
    
    def get_primary_company(self):
        """Get the primary company for this user (backward compatibility)"""
        return self.company
    
    def belongs_to_company(self, company):
        """Check if user belongs to a specific company (primary or membership)"""
        if self.company == company:
            return True
        return self.company_memberships.filter(company=company, is_active=True).exists()
    
    def get_company_role(self, company):
        """Get user's role in a specific company"""
        # Check primary company first
        if self.company == company:
            return self.role
        
        # Check additional memberships
        try:
            membership = self.company_memberships.get(company=company, is_active=True)
            return membership.role
        except UserCompanyMembership.DoesNotExist:
            return None

    @classmethod
    def get_by_uuid(cls, uuid_str):
        """Get user by UUID"""
        try:
            return cls.objects.get(uuid=uuid_str)
        except cls.DoesNotExist:
            return None
        except ValueError:
            return None



