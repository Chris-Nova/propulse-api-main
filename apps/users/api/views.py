from django.shortcuts import render
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from .serializers import (
    AdminRegistrationSerializer, LoginSerializer, UserSerializer, GoogleAuthSerializer, PhoneVerificationSerializer, EmailVerificationSerializer, ResendEmailVerificationSerializer, UserProfileSerializer, CompanyProfileSerializer, PasswordResetRequestSerializer, PasswordResetConfirmSerializer, ChangePasswordSerializer, CompanySetupSerializer, WaitlistSerializer, FetchUserByEmailSerializer)
from .service import UserService
from ..models import CompanyProfile
from apps.common.response_utils import server_error_response
from rest_framework_simplejwt.tokens import RefreshToken

import traceback

# Create your views here.

class AdminRegistrationView(APIView):
    permission_classes = [AllowAny]
    serializer_class = AdminRegistrationSerializer

    def post(self, request):
        try:
            result = UserService.register_admin(request.data, request)
            return result.to_response()
        except Exception:
            print(f"Registration error: {traceback.format_exc()}")
            return server_error_response()


class CompanySetupView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = CompanySetupSerializer

    def post(self, request):
        try:
            result = UserService.setup_company(request.data, request)
            return result.to_response()
        except Exception:
            print(f"Company setup error: {traceback.format_exc()}")
            return server_error_response()


class LoginView(APIView):
    permission_classes = [AllowAny]
    serializer_class = LoginSerializer

    def post(self, request):
        try:
            result = UserService.login(request.data, request)
            return result.to_response()
        except Exception:
            print(f"Login error: {traceback.format_exc()}")
            return server_error_response()


class GoogleAuthView(APIView):
    permission_classes = [AllowAny]
    serializer_class = GoogleAuthSerializer

    def post(self, request):
        try:
            result = UserService.google_auth(request.data, request)
            return result.to_response()
        except Exception:
            print(f"Google auth error: {traceback.format_exc()}")
            return server_error_response()


class EmailVerificationView(APIView):
    permission_classes = [AllowAny]
    serializer_class = EmailVerificationSerializer

    def post(self, request):
        try:
            result = UserService.verify_email(request.data, request)
            return result.to_response()
        except Exception:
            print(f"Email verification error: {traceback.format_exc()}")
            return server_error_response()


class ResendEmailVerificationView(APIView):
    """Resend email verification"""
    permission_classes = [AllowAny]
    serializer_class = ResendEmailVerificationSerializer
    
    def post(self, request):
        try:
            result = UserService.verify_email({'email': request.data.get('email'), 'resend': True}, request)
            return result.to_response()
        except Exception as e:
            error_trace = traceback.format_exc()
            print(f"Resend verification error: {error_trace}")
            return server_error_response()


class PhoneVerificationView(APIView):
    permission_classes = [AllowAny]
    serializer_class = PhoneVerificationSerializer

    def post(self, request):
        try:
            result = UserService.verify_phone(request.data, request)
            return result.to_response()
        except Exception:
            print(f"Phone verification error: {traceback.format_exc()}")
            return server_error_response()


class UserProfileView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = UserProfileSerializer

    def get(self, request):
        try:
            result = UserService.user_profile(request.user)
            return result.to_response()
        except Exception:
            print(f"User profile error: {traceback.format_exc()}")
            return server_error_response()

    def put(self, request):
        try:
            result = UserService.update_user_profile(request.user, request.data)
            return result.to_response()
        except Exception:
            print(f"User profile update error: {traceback.format_exc()}")
            return server_error_response()


class CompanyProfileView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = CompanyProfileSerializer

    def get(self, request):
        try:
            result = UserService.company_profile(request.user)
            return result.to_response()
        except Exception:
            print(f"Company profile error: {traceback.format_exc()}")
            return server_error_response()

    def put(self, request):
        try:
            result = UserService.update_company_profile(request.user, request.data)
            return result.to_response()
        except Exception:
            print(f"Company profile update error: {traceback.format_exc()}")
            return server_error_response()


class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]
    serializer_class = PasswordResetRequestSerializer

    def post(self, request):
        try:
            result = UserService.send_password_reset_otp(request.data, request)
            return result.to_response()
        except Exception:
            print(f"Password reset request error: {traceback.format_exc()}")
            return server_error_response()


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    serializer_class = PasswordResetConfirmSerializer

    def post(self, request):
        try:
            result = UserService.confirm_password_reset_otp(request.data, request)
            return result.to_response()
        except Exception:
            print(f"Password reset confirm error: {traceback.format_exc()}")
            return server_error_response()


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ChangePasswordSerializer

    def post(self, request):
        try:
            result = UserService.change_password(request.user, request.data)
            return result.to_response()
        except Exception:
            print(f"Change password error: {traceback.format_exc()}")
            return server_error_response()


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = None

    def post(self, request):
        try:
            result = UserService.logout(request.data, request)
            return result.to_response()
        except Exception:
            print(f"Logout error: {traceback.format_exc()}")
            return server_error_response()


class WaitlistView(APIView):
    permission_classes = [AllowAny]
    serializer_class = WaitlistSerializer

    def post(self, request):
        try:
            result = UserService.join_waitlist(request.data)
            return result.to_response()
        except Exception:
            print(f"Waitlist join error: {traceback.format_exc()}")
            return server_error_response()


class FetchUserByEmailView(APIView):
    permission_classes = [AllowAny]
    serializer_class = FetchUserByEmailSerializer

    def get(self, request):
        try:
            result = UserService.fetch_user_by_email(request.query_params)
            return result.to_response()
        except Exception:
            print(f"Fetch user by email error:I {traceback.format_exc()}")
            return server_error_response()




