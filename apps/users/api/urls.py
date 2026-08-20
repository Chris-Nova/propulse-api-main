from django.urls import path
from .views import (
    AdminRegistrationView, LoginView, GoogleAuthView, PhoneVerificationView, EmailVerificationView, ResendEmailVerificationView, UserProfileView, CompanyProfileView, CompanySetupView, PasswordResetRequestView, PasswordResetConfirmView, ChangePasswordView, LogoutView, WaitlistView, FetchUserByEmailView
)

urlpatterns = [
    path('register', AdminRegistrationView.as_view(), name='admin-register'),
    path('login', LoginView.as_view(), name='login'),
    path('company-setup', CompanySetupView.as_view(), name='company-setup'),
    path('google-auth', GoogleAuthView.as_view(), name='google-auth'),
    path('verify-email', EmailVerificationView.as_view(), name='verify-email'),
    path('resend-email-otp', ResendEmailVerificationView.as_view(), name='resend-email-verification'),
    path('profile', UserProfileView.as_view(), name='user-profile'),
    path('company-profile', CompanyProfileView.as_view(), name='company-profile'),
    path('password-reset-request', PasswordResetRequestView.as_view(), name='password-reset-request'),
    path('password-reset-confirm', PasswordResetConfirmView.as_view(), name='password-reset-confirm'),
    path('change-password', ChangePasswordView.as_view(), name='change-password'),
    path('logout', LogoutView.as_view(), name='logout'),
    path('waitlist', WaitlistView.as_view(), name='waitlist'),
    path('by-email', FetchUserByEmailView.as_view(), name='by-email'),
] 