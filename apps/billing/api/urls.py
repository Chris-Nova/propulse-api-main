from django.urls import path
from .views import (
    SubscriptionView,
    PlansListView,
    QuotaView,
    SetupIntentView,
    SubscriptionCreateView,
    PaymentIntentView,
    PaymentProcessView,
    StripeWebhookView
)

app_name = 'billing'

urlpatterns = [
    path('subscription', SubscriptionView.as_view(), name='subscription'),  # GET and PUT
    path('subscription/plans', PlansListView.as_view(), name='plans'),
    path('subscription/quota', QuotaView.as_view(), name='quota'),
    path('payment/setup', SetupIntentView.as_view(), name='setup_intent'),
    path('payment/subscription', SubscriptionCreateView.as_view(), name='create_subscription'),
    path('payment-intent', PaymentIntentView.as_view(), name='payment_intent'),
    path('subscription/payment/<str:payment_intent_reference>', PaymentProcessView.as_view(), name='process_payment'),
    path('webhooks/stripe', StripeWebhookView.as_view(), name='stripe_webhook'),
]


