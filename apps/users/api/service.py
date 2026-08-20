from django.contrib.auth import authenticate
from django.utils import timezone
from django.db import transaction
from django.utils.crypto import get_random_string
from rest_framework_simplejwt.tokens import RefreshToken
from apps.common.email_utils import send_verification_email, send_password_reset_otp, send_2fa_code_email, send_waitlist_confirmation_email, send_account_activation_confirmation_email
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests
from django.conf import settings
import random
import string
from datetime import timedelta
from rest_framework_simplejwt.exceptions import TokenError

from apps.common.response_builder import ResponseBuilder
from .serializers import (AdminRegistrationSerializer, LoginSerializer, 
                         GoogleAuthSerializer, UserSerializer, CompanySetupSerializer, 
                         CompanyProfileSerializer, UserProfileSerializer, 
                         EmailVerificationSerializer, PasswordResetRequestSerializer, 
                         PasswordResetConfirmSerializer, ChangePasswordSerializer, 
                         PhoneVerificationSerializer, WaitlistSerializer)
from apps.common.sms_utils import send_sms_verification_code
from ..models import User, CompanyProfile

class UserService:
    @staticmethod
    def _check_pending_invites(user):
        """Check if user has any pending team invites"""
        from apps.teams.models import TeamInvite
        
        pending_invites = TeamInvite.objects.filter(
            email=user.email,
            status='pending'
        ).filter(
            expires_at__gt=timezone.now()  # Not expired
        ).order_by('-created_at')
        
        if pending_invites.exists():
            # Return the most recent invite
            latest_invite = pending_invites.first()
            return {
                'has_pending_invites': True,
                'latest_invite_id': str(latest_invite.uuid),
                'total_pending': pending_invites.count()
            }
        
        return {
            'has_pending_invites': False,
            'latest_invite_id': None,
            'total_pending': 0
        }

    @staticmethod
    def _send_phone_verification(user):
        if user.phone:
            code = str(random.randint(100000, 999999))
            user.phone_verification_code = code
            user.phone_verification_expiry = timezone.now() + timedelta(minutes=10)
            user.phone_verified = False
            user.save()
            send_sms_verification_code(user.phone, code)

    @staticmethod
    @transaction.atomic
    def register_admin(data, request):
        """Handle admin registration logic"""
        serializer = AdminRegistrationSerializer(data=data)

        if not serializer.is_valid():
            return ResponseBuilder.error('validation', serializer.errors)
        
        try:
            # Check if user has pending invites and get the role from the invite
            from apps.teams.models import TeamInvite
            email = serializer.validated_data.get('email')
            pending_invite = TeamInvite.objects.filter(email=email, status='pending').first()
            
            # Set role based on invite, or default to 'admin' for direct signups
            if pending_invite:
                user_role = pending_invite.role  # Could be 'admin', 'collaborator', or 'client'
            else:
                user_role = 'admin'
            
            # Save the user 
            user = serializer.save()
            
            # Set auth method and role for email registration
            user.auth_method = 'email'
            user.role = user_role
            user.save()
            
            # Generate and send email verification OTP
            from ..models import EmailVerificationOTP
            otp = EmailVerificationOTP.generate_otp(user, expiration_minutes=5)
            verification_sent = send_verification_email(user, otp.code, request)
            
            # Prepare user data (without sensitive info)
            user_data = {
                'id': str(user.uuid), 
                'email': user.email,
                'first_name': user.first_name,
                'last_name': user.last_name,
                'is_email_verified': user.is_email_verified,
                'profile_completed': bool(user.first_name and user.last_name),
                'has_password': user.has_usable_password(),
                'auth_method': user.auth_method,
                'role': user.role,
            }
            
            # Check for pending invites
            pending_invite_info = UserService._check_pending_invites(user)
            
            response_data = {
                'user': user_data,
                'verification_otp_sent': verification_sent,
                'pending_invites': pending_invite_info
            }
            
            return ResponseBuilder.success('registration', response_data)
            
        except Exception as e:
            import traceback
            print(f"UserService.register_admin error: {traceback.format_exc()}")
            return ResponseBuilder.error('registration_failed')

    @staticmethod
    def login(data, request):
        try:
            serializer = LoginSerializer(data=data)
            if not serializer.is_valid():
                return ResponseBuilder.error('validation', serializer.errors)
            
            email = serializer.validated_data['email']
            password = serializer.validated_data['password']
            
            # First check if user exists
            try:
                user = User.objects.get(email=email)
            except User.DoesNotExist:
                return ResponseBuilder.error('invalid_credentials')
            
            # Check if user is active
            if not user.is_active:
                return ResponseBuilder.error('account_inactive')
            
            # Check if email is verified
            if not user.is_email_verified:
                return ResponseBuilder.error('email_not_verified', {
                    'message': 'Please verify your email address before logging in.',
                    'email': user.email
                })
            
            # Check password
            if not user.check_password(password):
                return ResponseBuilder.error('invalid_credentials')
            
            # Password is correct, proceed with login
            # Serialize user BEFORE updating last_login so is_first_login is correct
            from django.utils import timezone
            user_data = UserSerializer(user).data
            refresh = RefreshToken.for_user(user)

            # Update last_login timestamp
            user.last_login = timezone.now()
            user.save(update_fields=['last_login'])

            # Log login activity
            from apps.analytics.utils.activities import log_user_login
            log_user_login(user)
            
            # Check for pending invites
            pending_invite_info = UserService._check_pending_invites(user)
            
            # Check if user has a subscription plan
            has_subscription_plan = hasattr(user, 'subscription') and user.subscription.plan is not None
            
            response_data = {
                'user': user_data,
                'access_token': str(refresh.access_token),
                'refresh_token': str(refresh),
                'pending_invites': pending_invite_info,
                'has_subscription_plan': has_subscription_plan
            }
            return ResponseBuilder.success('login', response_data)
            
        except Exception:
            import traceback
            print(f"UserService.login error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error')



    @staticmethod
    def verify_google_token(token):
        """Verify Google ID token using official Google library"""
        try:
            idinfo = id_token.verify_oauth2_token(
                token, 
                google_requests.Request(), 
                settings.GOOGLE_OAUTH2_CLIENT_ID
            )
            
            # Extract user information
            google_user_info = {
                'email': idinfo.get('email'),
                'first_name': idinfo.get('given_name', ''),
                'last_name': idinfo.get('family_name', ''),
                'google_id': idinfo.get('sub'),
                'email_verified': idinfo.get('email_verified', False),
            }
            
            return google_user_info, None
            
        except ValueError as e:
            return None, f"Invalid Google token: {str(e)}"
        except Exception as e:
            return None, f"Error verifying Google token: {str(e)}"

    @staticmethod
    def google_auth(data, request):
        """Handle Google Authentication (both sign in and sign up)"""
        try:
            serializer = GoogleAuthSerializer(data=data)
            if not serializer.is_valid():
                return ResponseBuilder.error('validation', serializer.errors)
            
            google_token = serializer.validated_data['id_token']
            
            # Verify Google token
            google_user_info, error = UserService.verify_google_token(google_token)
            
            if error:
                return ResponseBuilder.error('google_token_invalid')
            
            email = google_user_info['email']
            
            # Check if user already exists
            user = User.objects.filter(email=email).first()
            
            if user:
                # EXISTING USER - Sign them in
                updated = False
                
                # Update Google ID if not set
                if not user.google_id and google_user_info['google_id']:
                    user.google_id = google_user_info['google_id']
                    updated = True
                # No global user roles needed - using project-level permissions
                
                # Update names if empty
                if not user.first_name and google_user_info['first_name']:
                    user.first_name = google_user_info['first_name']
                    updated = True
                    
                if not user.last_name and google_user_info['last_name']:
                    user.last_name = google_user_info['last_name']
                    updated = True
                
                # Mark email as verified if Google says it's verified
                if google_user_info['email_verified'] and not user.is_email_verified:
                    user.is_email_verified = True
                    updated = True
                
                if updated:
                    user.save()
                
                return UserService._complete_google_auth(user, request, is_new_user=False)
            
            else:
                # NEW USER - Create account
                # Check if user was invited and get the role from the invite
                from apps.teams.models import TeamInvite
                pending_invite = TeamInvite.objects.filter(email=email, status='pending').first()
                
                # Set role based on invite, or default to 'admin' for direct signups
                if pending_invite:
                    user_role = pending_invite.role  # Could be 'admin', 'collaborator', or 'client'
                else:
                    user_role = 'admin'
                
                user = User.objects.create_user(
                    email=email,
                    first_name=google_user_info['first_name'],
                    last_name=google_user_info['last_name'],
                    google_id=google_user_info['google_id'],
                    is_email_verified=google_user_info['email_verified'],
                    auth_method='google',
                    role=user_role,
                    password=None  # Google users don't have password
                )
                
                return UserService._complete_google_auth(user, request, is_new_user=True)
                
        except Exception:
            import traceback
            print(f"UserService.google_auth error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error')

    @staticmethod
    def _complete_google_auth(user, request, is_new_user=False):
        """Complete Google authentication process"""
        try:
            # Check if account is active
            if not user.is_active:
                return ResponseBuilder.error('account_deactivated')

            # Prepare user data BEFORE updating last_login so is_first_login is correct
            user_data = UserSerializer(user).data
            refresh = RefreshToken.for_user(user)
            access_token = refresh.access_token

            # Update last_login timestamp (after serialization so first-time login is detected)
            from django.utils import timezone
            user.last_login = timezone.now()
            user.save(update_fields=['last_login'])
            
            # Check for pending invites
            pending_invite_info = UserService._check_pending_invites(user)
            
            # Check if user has a subscription plan
            has_subscription_plan = hasattr(user, 'subscription') and user.subscription.plan is not None
            
            response_data = {
                'user': user_data,
                'access_token': str(access_token),  
                'refresh_token': str(refresh),
                'pending_invites': pending_invite_info,
                'has_subscription_plan': has_subscription_plan
            }
            
            if is_new_user:
                return ResponseBuilder.success('google_signup', response_data)
            else:
                return ResponseBuilder.success('google_signin', response_data)
        except Exception:
            import traceback
            print(f"UserService._complete_google_auth error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error')

    @staticmethod
    def _get_user_by_phone(phone):
        user = User.objects.filter(phone=phone).first()
        if not user:
            raise ValueError('user_not_found')
        return user

    @staticmethod
    def _validate_phone_code(user, code):
        if not user.phone_verification_code or not user.phone_verification_expiry:
            raise ValueError('invalid_credentials')
        if user.phone_verification_code != code:
            raise ValueError('invalid_credentials')
        if timezone.now() > user.phone_verification_expiry:
            raise ValueError('invalid_credentials')

    @staticmethod
    def verify_email(data, request):
        """Handle email verification and resend logic using OTP"""
        
        # Extract data from request
        email = data.get('email')
        otp_code = data.get('code')
        resend = data.get('resend', False)
        
        # Handle resend email verification OTP
        if resend:
            if not email:
                return ResponseBuilder.error('email_required')
            
            if not request:
                return ResponseBuilder.error('request_required')
            
            try:
                user = User.objects.get(email=email)
                
                # Check if email is already verified
                if user.is_email_verified:
                    return ResponseBuilder.error('email_already_verified')
                
                # Generate and send OTP
                from apps.users.models import EmailVerificationOTP
                otp = EmailVerificationOTP.generate_otp(user)
                if send_verification_email(user, otp.code, request):
                    return ResponseBuilder.success('email_verification_resent', {
                        'message': 'Email verification code has been resent!',
                        'email': email
                    })
                else:
                    return ResponseBuilder.error('resend_failed')
                    
            except User.DoesNotExist:
                return ResponseBuilder.error('user_not_found')
            except Exception as e:
                print(f"Failed to resend email verification OTP: {str(e)}")
                return ResponseBuilder.error('resend_failed')
        
        # Handle email verification with OTP
        if not email or not otp_code:
            return ResponseBuilder.error('validation', {'detail': 'Email and OTP code are required'})
        
        try:
            user = User.objects.get(email=email)
            
            # Check if email is already verified
            if user.is_email_verified:
                return ResponseBuilder.success('email_verification_successful', {
                    'email_verified': True,
                    'message': 'Email is already verified!'
                })
            
            # Verify OTP
            from apps.users.models import EmailVerificationOTP
            is_valid, message = EmailVerificationOTP.verify_otp(user, otp_code)
            
            if is_valid:
                # Mark email as verified
                user.is_email_verified = True
                user.save()
                
                # Send account activation confirmation email
                try:
                    send_account_activation_confirmation_email(user)
                except Exception as e:
                    print(f"Failed to send account activation confirmation email: {str(e)}")
                    # Don't fail the verification process if email sending fails
                
                return ResponseBuilder.success('email_verification_successful', {
                    'email_verified': True,
                    'message': 'Email successfully verified!'
                })
            else:
                # Check specific error messages and return appropriate error codes
                if "expired" in message.lower():
                    return ResponseBuilder.error('otp_expired', {
                        'message': message
                    })
                elif "already been used" in message.lower():
                    return ResponseBuilder.error('otp_already_used', {
                        'message': message
                    })
                elif "too many attempts" in message.lower():
                    return ResponseBuilder.error('otp_too_many_attempts', {
                        'message': message
                    })
                else:
                    return ResponseBuilder.error('otp_invalid', {
                        'message': message
                    })
                
        except User.DoesNotExist:
            return ResponseBuilder.error('user_not_found')
        except Exception as e:
            print(f"Error verifying email: {str(e)}")
            return ResponseBuilder.error('email_verification_failed')

    @staticmethod
    def verify_phone(data, request):
        try:
            serializer = PhoneVerificationSerializer(data=data)
            if not serializer.is_valid():
                return ResponseBuilder.error('validation', serializer.errors)
            phone = serializer.validated_data['phone']
            code = serializer.validated_data['code']
            user = UserService._get_user_by_phone(phone)
            UserService._validate_phone_code(user, code)
            user.phone_verified = True
            user.phone_verification_code = None
            user.phone_verification_expiry = None
            user.save()
            send_verification_email(user.email, user.first_name, code)
            return ResponseBuilder.success('login', {'phone_verified': True})
        except ValueError as e:
            return ResponseBuilder.error(str(e))
        except Exception:
            import traceback
            print(f"UserService.verify_phone error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error')

    @staticmethod
    def user_profile(user):
        try:
            serializer = UserProfileSerializer(user)
            return ResponseBuilder.success('profile_retrieved', serializer.data)
        except Exception:
            import traceback
            print(f"UserService.user_profile error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error')

    @staticmethod
    def _is_premium_user(user):
        """
        Check if user is on premium plan.
        TODO: Implement actual premium plan checking logic when subscription/billing system is added.
        For now, this is a placeholder that can be extended.
        """
        # Placeholder: Return False by default
        # This should be replaced with actual premium plan checking logic
        # Example: return user.subscription and user.subscription.plan == 'premium'
        return False

    @staticmethod
    def update_user_profile(user, data):
        try:
            # Check if user is trying to enable in_industry_mode
            if 'in_industry_mode' in data:
                new_value = data.get('in_industry_mode')
                # Convert string 'true'/'false' to boolean if needed, and check if enabling
                if isinstance(new_value, str):
                    new_value = new_value.lower() == 'true'
                
                # If trying to enable (set to True), check for active subscription (including trial)
                if new_value is True:
                    from apps.billing.utils import check_subscription_active
                    is_active, error_message = check_subscription_active(user)
                    
                    if not is_active:
                        return ResponseBuilder.error('premium_required', {
                            'message': error_message or 'Active subscription is required to enable industry mode.'
                        })
            
            serializer = UserProfileSerializer(user, data=data, partial=True)
            if not serializer.is_valid():
                return ResponseBuilder.error('validation', serializer.errors)
            serializer.save()
            return ResponseBuilder.success('profile_updated', serializer.data)
        except Exception as e:
            import traceback
            print(f"UserService.update_user_profile error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error', {'message': str(e)})

    @staticmethod
    def company_profile(user):
        try:
            if not user.company:
                return ResponseBuilder.error('not_found')
            serializer = CompanyProfileSerializer(user.company)
            return ResponseBuilder.success('profile_retrieved', serializer.data)
        except Exception:
            import traceback
            print(f"UserService.company_profile error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error')

    @staticmethod
    def update_company_profile(user, data):
        try:
            if not user.company:
                return ResponseBuilder.error('not_found')
            serializer = CompanyProfileSerializer(user.company, data=data, partial=True)
            if not serializer.is_valid():
                return ResponseBuilder.error('validation', serializer.errors)
            serializer.save()
            return ResponseBuilder.success('profile_updated', serializer.data)
        except Exception:
            import traceback
            print(f"UserService.update_company_profile error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error')

    @staticmethod
    def send_password_reset_otp(data, request, resend=False):
        """Send password reset OTP - handles both reset and initial setup for Google users"""
        
        # Handle resend password reset OTP
        if resend:
            email = data.get('email')
            if not email:
                return ResponseBuilder.error('email_required')
            
            if not request:
                return ResponseBuilder.error('request_required')
            
            try:
                user = User.objects.get(email=email)
                
                # Send OTP
                if send_password_reset_otp(user, request):
                    # Different message based on user type
                    if user.has_usable_password():
                        message = 'Password reset code has been resent to your email'
                        user_type = 'existing_password'
                    else:
                        message = 'Password setup code has been resent to your email'
                        user_type = 'no_password'
                    
                    return ResponseBuilder.success('password_reset_otp_resent', {
                        'email': email,
                        'message': message,
                        'user_type': user_type,
                        'auth_method': user.auth_method
                    })
                else:
                    return ResponseBuilder.error('password_reset_otp_resend_failed')
                    
            except User.DoesNotExist:
                # Return success for security (don't reveal if email exists)
                return ResponseBuilder.success('password_reset_otp_resent', {'email': email})
        
        # Handle regular password reset OTP request
        serializer = PasswordResetRequestSerializer(data=data)

        if not serializer.is_valid():
            return ResponseBuilder.error('validation', serializer.errors)

        email = serializer.validated_data['email']
        
        try:
            user = User.objects.get(email=email)
            
            # Send OTP
            if send_password_reset_otp(user, request):
                # Different message based on whether user has existing password
                if user.has_usable_password():
                    message = 'Password reset code sent to your email'
                    user_type = 'existing_password'
                else:
                    message = 'Password setup code sent to your email. You can now create a password for email login.'
                    user_type = 'no_password'
                
                return ResponseBuilder.success('password_reset_otp_sent', {
                    'email': email,
                    'message': message,
                    'user_type': user_type,
                    'auth_method': user.auth_method
                })
            else:
                return ResponseBuilder.error('password_reset_otp_failed')
                
        except User.DoesNotExist:
            # Return success for security (don't reveal if email exists)
            return ResponseBuilder.success('password_reset_otp_sent', {'email': email})

    @staticmethod
    def confirm_password_reset_otp(data, request):
        """Confirm password reset with OTP - handles both reset and initial setup"""
        serializer = PasswordResetConfirmSerializer(data=data)

        if not serializer.is_valid():
            return ResponseBuilder.error('validation', serializer.errors)

        email = serializer.validated_data['email']
        otp_code = serializer.validated_data['code']
        new_password = serializer.validated_data['new_password']

        try:
            user = User.objects.get(email=email)
            # Check if user had password before
            had_password_before = user.has_usable_password()
            # Verify OTP
            from ..models import PasswordResetOTP
            is_valid, message = PasswordResetOTP.verify_otp(user, otp_code)
            if is_valid:
                # Set new password
                user.set_password(new_password)
                
                user.save()
                
                # Determine available login methods after setting password
                available_methods = []
                if user.google_id:
                    available_methods.append('google')
                if user.has_usable_password():
                    available_methods.append('email')
                # Different success message based on operation type
                if had_password_before:
                    success_message = 'Password has been reset successfully'
                    operation_type = 'password_reset'
                else:
                    success_message = 'Password has been created successfully! You can now login with email and password.'
                    operation_type = 'password_created'
                return ResponseBuilder.success('password_reset_confirmed', {
                    'email': user.email,
                    'message': success_message,
                    'operation_type': operation_type,
                    'has_password': True,
                    'auth_method': user.auth_method,
                    'can_login_with': available_methods
                })
            else:
                # Check specific error messages and return appropriate error codes
                if "expired" in message.lower():
                    return ResponseBuilder.error('otp_expired', {
                        'message': message
                    })
                elif "already been used" in message.lower():
                    return ResponseBuilder.error('otp_already_used', {
                        'message': message
                    })
                elif "too many attempts" in message.lower():
                    return ResponseBuilder.error('otp_too_many_attempts', {
                        'message': message
                    })
                else:
                    return ResponseBuilder.error('otp_invalid', {
                        'message': message
                    })
        except User.DoesNotExist:
            return ResponseBuilder.error('otp_verification_failed')

    @staticmethod
    def change_password(user, data):
        """Change existing password for users who already have one"""
        serializer = ChangePasswordSerializer(data=data)

        if not serializer.is_valid():
            return ResponseBuilder.error('validation', serializer.errors)

        # Check if user has a password to change
        if not user.has_usable_password():
            return ResponseBuilder.error('no_password_set', {
                'message': 'No password is set. Use password reset to create a password.'
            })

        old_password = serializer.validated_data['old_password']
        new_password = serializer.validated_data['new_password']

        # Verify current password
        if not user.check_password(old_password):
            return ResponseBuilder.error('incorrect_current_password')

        try:
            # Set new password
            user.set_password(new_password)
            user.save()
            
            return ResponseBuilder.success('password_changed', {
                'email': user.email,
                'message': 'Password has been changed successfully',
                'has_password': True,
                'auth_method': user.auth_method
            })
            
        except Exception as e:
            import traceback
            print(f"UserService.change_password error: {traceback.format_exc()}")
            return ResponseBuilder.error('password_change_failed')

    @staticmethod
    def logout(data, request):
        try:
            refresh_token = data.get('refresh_token')
            if not refresh_token:
                return ResponseBuilder.error('validation', {'refresh_token': 'This field is required.'})
            token = RefreshToken(refresh_token)
            token.blacklist()
            return ResponseBuilder.success('logout', {'logout': True})
        except TokenError:
            return ResponseBuilder.error('invalid_credentials')
        except Exception:
            import traceback
            print(f"UserService.logout error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error')

    @staticmethod
    def setup_company(data, request):
        """Setup company profile for authenticated user"""
        try:
            # Check if user already has a company
            if request.user.company:
                return ResponseBuilder.error('company_already_exists', {'detail': 'Company profile already exists for this user.'})
            
            serializer = CompanySetupSerializer(data=data, context={'request': request})
            if not serializer.is_valid():
                return ResponseBuilder.error('validation', serializer.errors)
            
            company = serializer.save()
            return ResponseBuilder.success('company_created', CompanyProfileSerializer(company).data)
        except Exception:
            import traceback
            print(f"UserService.setup_company error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error')

    @staticmethod
    def join_waitlist(data):
        """Add user to waitlist and send confirmation email"""
        try:
            serializer = WaitlistSerializer(data=data)
            if not serializer.is_valid():
                return ResponseBuilder.error('validation', serializer.errors)
            
            # Create waitlist entry
            waitlist_entry = serializer.save()
            
            # Send email
            email_sent = send_waitlist_confirmation_email(
                email=waitlist_entry.email,
                name=waitlist_entry.name
            )
            
            if email_sent:
                return ResponseBuilder.success('waitlist_joined', {
                    'id': waitlist_entry.uuid,
                    'message': 'Successfully joined the waitlist. Check your email for confirmation.'
                })
            else:
                # Still return success but note email issue
                return ResponseBuilder.success('waitlist_joined', {
                    'id': waitlist_entry.uuid,
                    'message': 'Successfully joined the waitlist, but there was an issue sending the confirmation email.'
                })
                
        except Exception:
            import traceback
            print(f"UserService.join_waitlist error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error')

    @staticmethod
    def fetch_user_by_email(query_params):
        """Fetch user by email address"""
        try:
            # Extract email from query parameters
            email = query_params.get('email')
            if not email:
                return ResponseBuilder.error('validation', {'email': 'Email is required'})
            
            user = User.objects.get(email=email)
            
            # Return user data 
            user_data = {
                'id': str(user.uuid),
                'email': user.email,
                'first_name': user.first_name,
                'last_name': user.last_name,
                'phone': user.phone,

                'is_active': user.is_active,
                'date_joined': user.date_joined,
                'is_email_verified': user.is_email_verified,
                'profile_completed': bool(user.first_name and user.last_name),
                'company': {
                    'id': str(user.company.uuid),
                    'name': user.company.company_name
                } if user.company else None
            }
            
            return ResponseBuilder.success('user_found', user_data)
            
        except User.DoesNotExist:
            return ResponseBuilder.error('user_not_found', 'User with this email does not exist')
        except Exception as e:
            print(f"Fetch user by email error: {str(e)}")
            return ResponseBuilder.error('server_error', 'Failed to fetch user')
