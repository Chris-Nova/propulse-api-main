from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated, AllowAny
from apps.common.response_utils import server_error_response
from .service import BillingService
from .serializers import (
    PlanSerializer, SubscriptionSerializer, QuotaSerializer,
    PaymentIntentSerializer, SubscriptionCreateSerializer, SubscriptionUpdateSerializer
)
import traceback
import stripe
from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from decouple import config


class SubscriptionView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = SubscriptionSerializer

    def get(self, request):
        try:
            result = BillingService.get_user_subscription(request.user)
            return result.to_response()
        except Exception:
            print(f"SubscriptionView.get error: {traceback.format_exc()}")
            return server_error_response()
    
    def put(self, request):
        try:
            result = BillingService.update_subscription(request.data, request.user)
            return result.to_response()
        except Exception:
            print(f"SubscriptionView.put error: {traceback.format_exc()}")
            return server_error_response()


class PlansListView(APIView):
    permission_classes = [AllowAny]
    serializer_class = PlanSerializer

    def get(self, request):
        try:
            result = BillingService.get_all_plans()
            return result.to_response()
        except Exception:
            print(f"PlansListView.get error: {traceback.format_exc()}")
            return server_error_response()


class QuotaView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = QuotaSerializer

    def get(self, request):
        try:
            result = BillingService.get_user_quota(request.user)
            return result.to_response()
        except Exception:
            print(f"QuotaView.get error: {traceback.format_exc()}")
            return server_error_response()


class SetupIntentView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            result = BillingService.create_setup_intent(request.user)
            return result.to_response()
        except Exception:
            print(f"SetupIntentView.post error: {traceback.format_exc()}")
            return server_error_response()


class SubscriptionCreateView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = SubscriptionCreateSerializer

    def post(self, request):
        try:
            result = BillingService.create_subscription_with_trial(request.data, request.user)
            return result.to_response()
        except Exception:
            print(f"SubscriptionCreateView.post error: {traceback.format_exc()}")
            return server_error_response()


class PaymentIntentView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = PaymentIntentSerializer

    def post(self, request):
        try:
            result = BillingService.create_payment_intent(request.data, request.user)
            return result.to_response()
        except Exception:
            print(f"PaymentIntentView.post error: {traceback.format_exc()}")
            return server_error_response()


class PaymentProcessView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = SubscriptionSerializer

    def post(self, request, payment_intent_reference):
        try:
            result = BillingService.process_payment(payment_intent_reference, request.user)
            return result.to_response()
        except Exception:
            print(f"PaymentProcessView.post error: {traceback.format_exc()}")
            return server_error_response()


@method_decorator(csrf_exempt, name='dispatch')
class StripeWebhookView(APIView):
    """Handle Stripe webhook events"""
    permission_classes = [AllowAny]

    def post(self, request):
        try:
            payload = request.body
            sig_header = request.META.get('HTTP_STRIPE_SIGNATURE')
            webhook_secret = config('STRIPE_WEBHOOK_SECRET', default='')

            if not webhook_secret:
                return JsonResponse({'error': 'Webhook secret not configured'}, status=500)

            try:
                event = stripe.Webhook.construct_event(
                    payload, sig_header, webhook_secret
                )
            except ValueError:
                # Invalid payload
                return JsonResponse({'error': 'Invalid payload'}, status=400)
            except stripe.error.SignatureVerificationError:
                # Invalid signature
                return JsonResponse({'error': 'Invalid signature'}, status=400)

            # Handle the event
            BillingService.handle_stripe_webhook(event)

            return JsonResponse({'status': 'success'})
        except Exception:
            print(f"StripeWebhookView.post error: {traceback.format_exc()}")
            return JsonResponse({'error': 'Webhook processing failed'}, status=500)

