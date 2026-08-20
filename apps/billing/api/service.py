from django.db import transaction
from django.conf import settings
from django.utils import timezone
from django.shortcuts import get_object_or_404
from apps.common.response_builder import ResponseBuilder
from ..models import Plan, Subscription, Quota
from .serializers import PlanSerializer, SubscriptionSerializer, QuotaSerializer
import traceback
import stripe
from decouple import config
from datetime import datetime, timedelta

# Initialize Stripe
stripe.api_key = config('STRIPE_SECRET_KEY', default='')
STRIPE_WEBHOOK_SECRET = config('STRIPE_WEBHOOK_SECRET', default='')


class BillingService:
    """Service layer for billing operations"""

    @staticmethod
    def get_all_plans():
        """Retrieve all subscription plans"""
        try:
            # Auto-create plans if they don't exist
            BillingService._ensure_plans_exist()
            
            # Order plans: Basic, Pro, Enterprise
            plans = Plan.objects.filter(is_active=True)
            plan_order = {'basic': 1, 'pro': 2, 'enterprise': 3}
            plans_list = list(plans)
            plans_list.sort(key=lambda p: plan_order.get(p.name, 999))
            serializer = PlanSerializer(plans_list, many=True)
            return ResponseBuilder.success('subscription_plans_retrieved', serializer.data)
        except Exception:
            print(f"BillingService.get_all_plans error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error')
    
    @staticmethod
    def _ensure_plans_exist():
        """Ensure all plans exist in database - auto-creates if missing, updates if they exist"""
        # Auto-create plans from pricing model (or update existing ones)
        plans_data = [
            {
                "name": "basic",
                "display_name": "Basic",
                "price": 16.00,
                "billing_unit": "per_company",
                "min_users": 1,
                "is_self_checkout_allowed": True,
                "trial_days": 0,
                "storage_allocated": 2147483648,  # 2GB
                "active_projects_allocated": "5",
                "active_projects_is_monthly": True,
                "admin_users_allocated": "1",
                "features": {
                    "active_projects": {"text": "5 Active projects per month (or 60 per year)", "supported": True},
                    "archived_projects": {"text": "Unlimited archived projects", "supported": True},
                    "milestone_tracking": {"text": "Project creation and milestone tracking", "supported": True},
                    "client_project_view": {"text": "Client-facing project view", "supported": True},
                    "client_updates": {"text": "Automated client updates (email + in-app)", "supported": True},
                    "activity_logs": {"text": "Activity logs", "supported": True},
                    "storage": {"text": "Storage (max 2GB)", "supported": True},
                    "users": {"text": "Single admin user", "supported": True},
                    "support": {"text": "Support", "supported": True},
                    "team_chat": {"text": "Internal team chat (per project)", "supported": False},
                    "role_based_permissions": {"text": "Role-based permissions", "supported": False},
                    "cross_platform_messaging": {"text": "Cross-project messaging", "in_development": True, "supported": False},
                    "mentions_and_notifications": {"text": "Mentions and notifications", "in_development": True, "supported": False},
                    "client_approval_workflow": {"text": "Client update approval workflow", "in_development": True, "supported": False},
                    "workspace": {"text": "Multiple workspaces", "in_development": True, "supported": False},
                    "white_labeling": {"text": "White-labeling (logo, domain, client portal)", "supported": False},
                    "api_access": {"text": "API access & integrations", "in_development": True, "supported": False},
                    "onboarding_and_data_migration": {"text": "Custom onboarding & data migration", "in_development": True, "supported": False},
                    "account_manager": {"text": "Dedicated account manager", "in_development": True, "supported": False}
                }
            },
            {
                "name": "pro",
                "display_name": "Pro",
                "price": 8.00,
                "billing_unit": "per_seat",
                "min_users": 2,
                "is_self_checkout_allowed": True,
                "trial_days": 0,
                "storage_allocated": 53687091200,  # 50GB
                "active_projects_allocated": "unlimited",
                "active_projects_is_monthly": False,
                "admin_users_allocated": "1",
                "features": {
                    "active_projects": {"text": "Unlimited active projects", "supported": True},
                    "archived_projects": {"text": "Unlimited archived projects", "supported": True},
                    "milestone_tracking": {"text": "Project creation and milestone tracking", "supported": True},
                    "client_project_view": {"text": "Client-facing project view", "supported": True},
                    "client_updates": {"text": "Automated client updates (email + in-app)", "supported": True},
                    "activity_logs": {"text": "Activity logs", "supported": True},
                    "storage": {"text": "Storage (max 50GB)", "supported": True},
                    "users": {"text": "Single admin user", "supported": True},
                    "support": {"text": "Support", "supported": True},
                    "team_chat": {"text": "Internal team chat (per project)", "supported": True},
                    "role_based_permissions": {"text": "Role-based permissions", "supported": True},
                    "cross_platform_messaging": {"text": "Cross-project messaging", "in_development": True, "supported": True},
                    "mentions_and_notifications": {"text": "Mentions and notifications", "in_development": True, "supported": True},
                    "client_approval_workflow": {"text": "Client update approval workflow", "in_development": True, "supported": True},
                    "workspace": {"text": "Multiple workspaces", "in_development": True, "supported": False},
                    "white_labeling": {"text": "White-labeling (logo, domain, client portal)", "supported": False},
                    "api_access": {"text": "API access & integrations", "in_development": True, "supported": False},
                    "onboarding_and_data_migration": {"text": "Custom onboarding & data migration", "in_development": True, "supported": False},
                    "account_manager": {"text": "Dedicated account manager", "in_development": True, "supported": False}
                }
            },
            {
                "name": "enterprise",
                "display_name": "Enterprise",
                "price": 399.00,
                "billing_unit": "per_company",
                "min_users": 1,
                "is_self_checkout_allowed": False,
                "trial_days": 0,
                "storage_allocated": 53687091200,  # 50GB
                "active_projects_allocated": "unlimited",
                "active_projects_is_monthly": False,
                "admin_users_allocated": "unlimited",
                "features": {
                    "active_projects": {"text": "Unlimited active projects", "supported": True},
                    "archived_projects": {"text": "Unlimited archived projects", "supported": True},
                    "milestone_tracking": {"text": "Project creation and milestone tracking", "supported": True},
                    "client_project_view": {"text": "Client-facing project view", "supported": True},
                    "client_updates": {"text": "Automated client updates (email + in-app)", "supported": True},
                    "activity_logs": {"text": "Activity logs", "supported": True},
                    "storage": {"text": "Storage (max 50GB)", "supported": True},
                    "users": {"text": "Unlimited users (fair-use)", "supported": True},
                    "support": {"text": "Support (SLA-backed)", "supported": True},
                    "team_chat": {"text": "Internal team chat (per project)", "supported": True},
                    "role_based_permissions": {"text": "Advanced permissions + audit logs", "supported": True},
                    "cross_platform_messaging": {"text": "Cross-project messaging", "in_development": True, "supported": True},
                    "mentions_and_notifications": {"text": "Mentions and notifications", "in_development": True, "supported": True},
                    "client_approval_workflow": {"text": "Client update approval workflow", "in_development": True, "supported": True},
                    "workspace": {"text": "Multiple workspaces", "in_development": True, "supported": True},
                    "white_labeling": {"text": "White-labeling (logo, domain, client portal)", "supported": True},
                    "api_access": {"text": "API access & integrations", "in_development": True, "supported": True},
                    "onboarding_and_data_migration": {"text": "Custom onboarding & data migration", "in_development": True, "supported": True},
                    "account_manager": {"text": "Dedicated account manager", "in_development": True, "supported": True}
                }
            }
        ]
        
        for plan_data in plans_data:
            plan, created = Plan.objects.get_or_create(
                name=plan_data['name'],
                defaults={
                    'display_name': plan_data['display_name'],
                    'price': plan_data['price'],
                    'billing_unit': plan_data['billing_unit'],
                    'min_users': plan_data['min_users'],
                    'is_self_checkout_allowed': plan_data['is_self_checkout_allowed'],
                    'trial_days': plan_data['trial_days'],
                    'storage_allocated': plan_data.get('storage_allocated', 0),
                    'active_projects_allocated': plan_data.get('active_projects_allocated', 'unlimited'),
                    'active_projects_is_monthly': plan_data.get('active_projects_is_monthly', False),
                    'admin_users_allocated': plan_data.get('admin_users_allocated', 'unlimited'),
                    'features': plan_data['features'],
                    'is_active': True
                }
            )
            
            # Update existing plans to ensure features are always current
            if not created:
                plan.display_name = plan_data['display_name']
                plan.price = plan_data['price']
                plan.billing_unit = plan_data['billing_unit']
                plan.min_users = plan_data['min_users']
                plan.is_self_checkout_allowed = plan_data['is_self_checkout_allowed']
                plan.trial_days = plan_data['trial_days']
                plan.storage_allocated = plan_data.get('storage_allocated', 0)
                plan.active_projects_allocated = plan_data.get('active_projects_allocated', 'unlimited')
                plan.active_projects_is_monthly = plan_data.get('active_projects_is_monthly', False)
                plan.admin_users_allocated = plan_data.get('admin_users_allocated', 'unlimited')
                plan.features = plan_data['features']
                plan.is_active = True
                plan.save()

    @staticmethod
    def get_user_subscription(user):
        """Get user's subscription"""
        try:
            subscription, created = Subscription.objects.get_or_create(
                user=user,
                defaults={
                    'status': 'inactive',
                    'plan': None
                }
            )
            
            # Only create quota if user has an active plan
            if subscription.plan:
                if created or not hasattr(subscription, 'quota'):
                    plan_name = subscription.plan.name
                    BillingService._create_quota_for_subscription(subscription, plan_name)
            
            serializer = SubscriptionSerializer(subscription)
            return ResponseBuilder.success('subscription_retrieved', serializer.data)
        except Exception:
            print(f"BillingService.get_user_subscription error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error')

    @staticmethod
    def get_user_quota(user):
        """Get user's quota - only returns quota if user has an active plan"""
        try:
            try:
                subscription = Subscription.objects.get(user=user)
            except Subscription.DoesNotExist:
                return ResponseBuilder.error('not_found', {'message': 'No subscription found'})
            
            # Only return quota if user has an active plan
            if not subscription.plan:
                return ResponseBuilder.error('permission_denied', {
                    'message': 'No active subscription plan. Please subscribe to access quota.'
                })
            
            # Create quota if it doesn't exist
            if not hasattr(subscription, 'quota'):
                plan_name = subscription.plan.name
                BillingService._create_quota_for_subscription(subscription, plan_name)
            
            serializer = QuotaSerializer(subscription.quota)
            return ResponseBuilder.success('quota_retrieved', serializer.data)
        except Exception:
            print(f"BillingService.get_user_quota error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error')

    @staticmethod
    def create_setup_intent(user):
        """Create Stripe SetupIntent to collect card details without charging"""
        try:
            # Check if customer already exists on Stripe by email
            customers = stripe.Customer.search(
                query=f'email:"{user.email}"'
            )
            
            customer = customers.data[0] if customers.data else None
            
            if not customer:
                # Create new Stripe customer
                customer = stripe.Customer.create(
                    email=user.email,
                    name=f"{user.first_name} {user.last_name}",
                    metadata={
                        'user_id': str(user.uuid),
                        'source': 'ProPulse App',
                        'company_id': str(user.company.uuid) if user.company else ''
                    }
                )
            
            # Create SetupIntent to collect card details (no charge)
            setup_intent = stripe.SetupIntent.create(
                payment_method_types=['card'],
                customer=customer.id,
                usage='off_session'
            )
            
            # Update or create subscription record with customer ID
            subscription, _ = Subscription.objects.get_or_create(
                user=user,
                defaults={
                    'status': 'inactive',
                    'stripe_customer_id': customer.id
                }
            )
            
            # Update customer ID if it wasn't set
            if not subscription.stripe_customer_id:
                subscription.stripe_customer_id = customer.id
                subscription.save()
            
            return ResponseBuilder.success('setup_intent_created', {
                'client_secret': setup_intent.client_secret,
                'customer': {
                    'id': customer.id,
                    'email': customer.email,
                    'name': customer.name,
                    'metadata': customer.metadata
                }
            })
        except stripe.error.StripeError as e:
            print(f"Stripe error in create_setup_intent: {str(e)}")
            return ResponseBuilder.error('server_error', {
                'message': f'Stripe error: {str(e)}'
            })
        except Exception:
            print(f"BillingService.create_setup_intent error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error')

    @staticmethod
    @transaction.atomic
    def create_subscription_with_trial(data, user):
        """Create Stripe subscription with 30-day trial after card collection"""
        try:
            from .serializers import SubscriptionCreateSerializer
            serializer = SubscriptionCreateSerializer(data=data)
            if not serializer.is_valid():
                return ResponseBuilder.error('validation', serializer.errors)
            
            validated_data = serializer.validated_data
            customer_id = validated_data.get('customer_id')
            payment_method = validated_data.get('payment_method')
            plan_name = validated_data.get('plan_name')
            quantity = validated_data.get('quantity', 1)
            
            # Verify customer exists and belongs to user
            try:
                customer = stripe.Customer.retrieve(customer_id)
                if customer.email != user.email:
                    return ResponseBuilder.error('permission_denied', {
                        'message': 'Customer does not belong to this user'
                    })
            except stripe.error.StripeError as e:
                return ResponseBuilder.error('not_found', {
                    'message': f'Customer not found: {str(e)}'
                })
            
            # Check if user already has an active subscription or trial expired
            try:
                existing_subscription = Subscription.objects.get(user=user)
                if existing_subscription.status in ['active', 'trialing']:
                    return ResponseBuilder.error('validation', {
                        'message': 'Trial subscription already activated',
                        'code': 'trial_subscription_already_activated'
                    })
                if existing_subscription.is_trial_expired:
                    return ResponseBuilder.error('validation', {
                        'message': 'Trial period has expired. Cannot activate trial again.',
                        'code': 'trial_expired'
                    })
            except Subscription.DoesNotExist:
                pass
            
            # IMPORTANT: Always use Basic plan for Stripe subscription (for trial)
            # But we'll save Enterprise plan in database with is_trial=True
            try:
                basic_plan = Plan.objects.get(name='basic', is_active=True)
                enterprise_plan = Plan.objects.get(name='enterprise', is_active=True)
            except Plan.DoesNotExist:
                return ResponseBuilder.error('not_found', {
                    'message': 'Basic or Enterprise plan not found'
                })
            
            # Search Stripe for Basic plan product (for trial subscription)
            try:
                basic_products = stripe.Product.search(
                    query='metadata["plan_name"]:"basic"'
                )
                
                if not basic_products.data:
                    return ResponseBuilder.error('not_found', {
                        'message': 'Stripe product not found for Basic plan'
                    })
                
                basic_stripe_product = basic_products.data[0]
                
                # Get price from Basic product's default_price
                if not basic_stripe_product.default_price:
                    return ResponseBuilder.error('server_error', {
                        'message': 'No default price found for Stripe Basic product'
                    })
                
                if isinstance(basic_stripe_product.default_price, str):
                    basic_stripe_price_id = basic_stripe_product.default_price
                else:
                    basic_stripe_price_id = basic_stripe_product.default_price.id
                    
            except stripe.error.StripeError as e:
                return ResponseBuilder.error('server_error', {
                    'message': f'Error searching Stripe products: {str(e)}'
                })
            
            # Create Stripe subscription with Basic plan and 30-day trial
            try:
                stripe_subscription = stripe.Subscription.create(
                    customer=customer_id,
                    items=[{
                        'price': basic_stripe_price_id,
                        'quantity': 1
                    }],
                    default_payment_method=payment_method,
                    trial_period_days=1,
                    payment_settings={
                        'save_default_payment_method': 'on_subscription'
                    },
                    expand=['latest_invoice.payment_intent'],
                    metadata={
                        'user_id': str(user.uuid),
                        'plan_name': 'basic',  # Stripe subscription uses Basic
                        'trial_plan': 'enterprise',  # But database will have Enterprise
                        'company_id': str(user.company.uuid) if user.company else ''
                    }
                )
            except stripe.error.StripeError as e:
                return ResponseBuilder.error('server_error', {
                    'message': f'Failed to create Stripe subscription: {str(e)}'
                })
            
            # Calculate trial end date (30 days from now)
            trial_end_dt = timezone.now() + timedelta(days=1)
            
            # Create/update subscription in database with Enterprise plan and is_trial=True
            subscription, created = Subscription.objects.select_for_update().get_or_create(
                user=user,
                defaults={
                    'status': 'trialing',
                    'plan': enterprise_plan,
                    'stripe_subscription_id': stripe_subscription.id,
                    'stripe_customer_id': customer_id,
                    'stripe_payment_method': payment_method,
                    'is_trial': True,
                    'is_trial_expired': False,
                    'start_date': timezone.now(),
                    'end_date': trial_end_dt
                }
            )
            
            if not created:
                # Update existing subscription - preserve Enterprise plan if already set
                subscription.status = 'trialing'
                # Only update plan if it's not already Enterprise (preserve Enterprise during trial)
                if subscription.plan != enterprise_plan:
                    subscription.plan = enterprise_plan
                subscription.stripe_subscription_id = stripe_subscription.id
                subscription.stripe_customer_id = customer_id
                subscription.stripe_payment_method = payment_method
                subscription.is_trial = True
                subscription.is_trial_expired = False
                subscription.start_date = timezone.now()
                subscription.end_date = trial_end_dt
                subscription.save()
            
            # Create quota for Enterprise plan (trial gives Enterprise features)
            BillingService._create_quota_for_subscription(subscription, 'enterprise')
            
            serializer = SubscriptionSerializer(subscription)
            return ResponseBuilder.success('subscription_created', serializer.data)
                
        except Exception:
            print(f"BillingService.create_subscription_with_trial error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error')

    @staticmethod
    def create_payment_intent(data, user):
        """Create Stripe payment intent for checkout"""
        try:
            # Validate input data
            from .serializers import PaymentIntentSerializer
            serializer = PaymentIntentSerializer(data=data)
            if not serializer.is_valid():
                return ResponseBuilder.error('validation', serializer.errors)
            
            validated_data = serializer.validated_data
            plan_id = validated_data.get('plan_id')
            plan_name = validated_data.get('plan_name')
            success_url = validated_data.get('success_url')
            cancel_url = validated_data.get('cancel_url')
            is_trial = validated_data.get('is_trial', False)
            user_count = validated_data.get('user_count', 1)

            # Get plan from database
            try:
                if plan_id:
                    plan = Plan.objects.get(uuid=plan_id, is_active=True)
                elif plan_name:
                    plan = Plan.objects.get(name=plan_name, is_active=True)
                else:
                    return ResponseBuilder.error('validation', {'plan': 'Either plan_id or plan_name is required'})
            except Plan.DoesNotExist:
                return ResponseBuilder.error('not_found', {'plan': 'Plan not found'})

            # Block Enterprise plan from self-checkout
            if not plan.is_self_checkout_allowed:
                return ResponseBuilder.error('validation', {
                    'plan': 'This plan is only available through sales. Please contact us for Enterprise pricing.'
                })

            # For Pro plan, validate minimum users
            if plan.name == 'pro':
                if user_count < plan.min_users:
                    return ResponseBuilder.error('validation', {
                        'user_count': f'Pro plan requires a minimum of {plan.min_users} users'
                    })

            # Search Stripe for product by metadata.plan_name
            stripe_price_id = None
            stripe_product_id = None
            
            try:
                # Search Stripe products by metadata.plan_name
                products = stripe.Product.search(
                    query=f'metadata["plan_name"]:"{plan.name}"'
                )
                
                if not products.data:
                    return ResponseBuilder.error('not_found', {
                        'message': f'Stripe product not found for plan: {plan.name}'
                    })
                
                stripe_product = products.data[0]
                stripe_product_id = stripe_product.id
                
                # Get price from product's default_price
                if stripe_product.default_price:
                    if isinstance(stripe_product.default_price, str):
                        stripe_price_id = stripe_product.default_price
                    else:
                        stripe_price_id = stripe_product.default_price.id
                else:
                    return ResponseBuilder.error('server_error', {
                        'message': f'No default price found for Stripe product: {plan.name}'
                    })
                    
            except stripe.error.StripeError as e:
                return ResponseBuilder.error('server_error', {
                    'message': f'Error searching Stripe products: {str(e)}'
                })
            
            # Update plan with Stripe IDs (optional - for caching/reference)
            if not plan.stripe_price_id or not plan.stripe_product_id:
                plan.stripe_price_id = stripe_price_id
                plan.stripe_product_id = stripe_product_id
                plan.save()

            # Create or get Stripe customer
            subscription, _ = Subscription.objects.get_or_create(
                user=user,
                defaults={'status': 'inactive'}
            )

            customer_id = subscription.stripe_customer_id
            if not customer_id:
                # Create Stripe customer
                customer = stripe.Customer.create(
                    email=user.email,
                    name=f"{user.first_name} {user.last_name}",
                    metadata={
                        'user_id': str(user.uuid),
                        'company_id': str(user.company.uuid) if user.company else ''
                    }
                )
                customer_id = customer.id
                subscription.stripe_customer_id = customer_id
                subscription.save()

            checkout_mode = 'subscription'
            
            # Build line items using Price ID from Stripe
            line_items = [{
                'price': stripe_price_id,
                'quantity': 1,
            }]
            
            # For Pro plan, quantity is number of users
            if plan.name == 'pro':
                line_items[0]['quantity'] = user_count
            
            # Create Stripe Checkout Session
            checkout_params = {
                'customer': customer_id,
                'payment_method_types': ['card'],
                'line_items': line_items,
                'mode': checkout_mode,
                'success_url': success_url,
                'cancel_url': cancel_url,
                'metadata': {
                    'user_id': str(user.uuid),
                    'plan_id': str(plan.uuid),
                    'plan_name': plan.name,
                    'is_trial': str(is_trial)
                }
            }
            
            # Add trial period for 30-day trial
            # IMPORTANT: For trial, use Basic plan price so Stripe charges Basic after trial
            if is_trial:
                try:
                    basic_products = stripe.Product.search(
                        query='metadata["plan_name"]:"basic"'
                    )
                    
                    if basic_products.data:
                        basic_product = basic_products.data[0]
                        basic_price_id = None
                        
                        # Get price from product's default_price
                        if basic_product.default_price:
                            if isinstance(basic_product.default_price, str):
                                basic_price_id = basic_product.default_price
                            else:
                                basic_price_id = basic_product.default_price.id
                        else:
                            # Fallback: search for active prices
                            basic_prices = stripe.Price.search(
                                query=f'product:"{basic_product.id}" AND active:"true"'
                            )
                            if basic_prices.data:
                                basic_price_id = basic_prices.data[0].id
                        
                        if basic_price_id:
                            # Use Basic plan price for trial subscription
                            checkout_params['line_items'] = [{
                                'price': basic_price_id,
                                'quantity': 1,
                            }]
                except stripe.error.StripeError as e:
                    print(f"Error searching for Basic plan in Stripe: {str(e)}")
                    # Fallback to original plan if Basic not found
                
                checkout_params['subscription_data'] = {
                    'trial_period_days': 30,
                    'metadata': {
                        'is_trial': 'true',
                        'trial_plan': 'basic',
                        'original_plan_id': str(plan.uuid)
                    }
                }
            
            checkout_session = stripe.checkout.Session.create(**checkout_params)

            return ResponseBuilder.success('payment_intent_created', {
                'checkout_session_id': checkout_session.id,
                'url': checkout_session.url,
                'client_secret': checkout_session.client_secret
            })
        except stripe.error.StripeError as e:
            print(f"Stripe error: {str(e)}")
            return ResponseBuilder.error('server_error', {'message': f'Payment processing error: {str(e)}'})
        except Exception:
            print(f"BillingService.create_payment_intent error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error')

    @staticmethod
    @transaction.atomic
    def process_payment(payment_intent_id, user):
        try:
            plan_id = None
            customer_id = None
            subscription_id = None
            checkout_session = None
            
            try:
                checkout_session = stripe.checkout.Session.retrieve(payment_intent_id)
                
                # CRITICAL SECURITY CHECK: Verify payment actually succeeded
                if checkout_session.payment_status != 'paid':
                    return ResponseBuilder.error('validation', {
                        'message': f'Payment not completed. Status: {checkout_session.payment_status}'
                    })
                
                # Verify session is completed
                if checkout_session.status != 'complete':
                    return ResponseBuilder.error('validation', {
                        'message': f'Checkout session not completed. Status: {checkout_session.status}'
                    })
                
                plan_id = checkout_session.metadata.get('plan_id') if checkout_session.metadata else None
                customer_id = checkout_session.customer
                
                # Verify user matches metadata (security check)
                metadata_user_id = checkout_session.metadata.get('user_id') if checkout_session.metadata else None
                if metadata_user_id and str(user.uuid) != metadata_user_id:
                    return ResponseBuilder.error('permission_denied', {
                        'message': 'Payment does not belong to this user'
                    })
                
                # If it's a subscription, get the subscription instead
                if checkout_session.mode == 'subscription' and checkout_session.subscription:
                    subscription_id = checkout_session.subscription
                    subscription_obj = stripe.Subscription.retrieve(subscription_id)
                    return BillingService._process_subscription_from_stripe(subscription_obj, user)
                
                # For one-time payments, get payment intent
                if checkout_session.payment_intent:
                    payment_intent = stripe.PaymentIntent.retrieve(checkout_session.payment_intent)
                    # Verify payment intent status
                    if payment_intent.status != 'succeeded':
                        return ResponseBuilder.error('validation', {
                            'message': f'Payment intent not succeeded. Status: {payment_intent.status}'
                        })
                    if not plan_id:
                        plan_id = payment_intent.metadata.get('plan_id') if payment_intent.metadata else None
            except stripe.error.InvalidRequestError:
                # Try to retrieve as payment intent directly
                try:
                    payment_intent = stripe.PaymentIntent.retrieve(payment_intent_id)
                    # CRITICAL: Verify payment succeeded
                    if payment_intent.status != 'succeeded':
                        return ResponseBuilder.error('validation', {
                            'message': f'Payment not succeeded. Status: {payment_intent.status}'
                        })
                    plan_id = payment_intent.metadata.get('plan_id') if payment_intent.metadata else None
                    customer_id = payment_intent.customer if hasattr(payment_intent, 'customer') else None
                except stripe.error.InvalidRequestError:
                    return ResponseBuilder.error('validation', {'message': 'Payment intent or session not found'})

            if not plan_id:
                return ResponseBuilder.error('validation', {'message': 'Plan information not found in payment'})

            try:
                plan = Plan.objects.get(uuid=plan_id)
            except Plan.DoesNotExist:
                return ResponseBuilder.error('not_found', {'plan': 'Plan not found'})

            # Check if this is a trial subscription
            is_trial = False
            if checkout_session:
                if hasattr(checkout_session, 'metadata') and checkout_session.metadata:
                    is_trial = checkout_session.metadata.get('is_trial', 'false') == 'true'
            
            # Check if subscription already exists (idempotency check)
            existing_subscription = Subscription.objects.filter(
                user=user,
                stripe_customer_id=customer_id
            ).first()
            
            if existing_subscription and existing_subscription.stripe_subscription_id:
                # Subscription already processed - return existing
                serializer = SubscriptionSerializer(existing_subscription)
                return ResponseBuilder.success('subscription_activated', serializer.data)
            
            # Update or create subscription with database lock
            subscription, created = Subscription.objects.select_for_update().get_or_create(
                user=user,
                defaults={
                    'status': 'trialing' if is_trial else 'active',
                    'plan': plan,
                    'start_date': timezone.now(),
                    'stripe_customer_id': customer_id,
                    'is_trial': is_trial
                }
            )

            if not created:
                # Check if already activated to prevent duplicate processing
                if subscription.status in ['active', 'trialing'] and subscription.plan == plan:
                    serializer = SubscriptionSerializer(subscription)
                    return ResponseBuilder.success('subscription_activated', serializer.data)
                
                subscription.status = 'trialing' if is_trial else 'active'
                subscription.plan = plan
                subscription.start_date = timezone.now()
                subscription.end_date = None
                subscription.cancelled_at = None
                subscription.is_trial = is_trial
                if customer_id:
                    subscription.stripe_customer_id = customer_id
                subscription.save()
            
            # Set trial end date (30 days from now) - use end_date instead
            if is_trial:
                subscription.end_date = timezone.now() + timedelta(days=1)
                subscription.save()

            # Create or update quota (for trial, use Basic plan quota)
            quota_plan_name = 'basic' if is_trial else plan.name
            BillingService._create_quota_for_subscription(subscription, quota_plan_name)

            try:
                from apps.common.email_utils import send_payment_successful_email
                plan_name = plan.display_name
                plan_price = float(plan.price)
                send_payment_successful_email(user, plan_name, plan_price)
            except Exception as e:
                print(f"Failed to send payment success email: {str(e)}")

            serializer = SubscriptionSerializer(subscription)
            return ResponseBuilder.success('subscription_activated', serializer.data)
        except stripe.error.StripeError as e:
            print(f"Stripe error: {str(e)}")
            return ResponseBuilder.error('server_error', {'message': f'Payment processing error: {str(e)}'})
        except Exception:
            print(f"BillingService.process_payment error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error')

    @staticmethod
    @transaction.atomic
    def _process_subscription_from_stripe(stripe_subscription, user):
        """Process subscription from Stripe subscription object"""
        try:
            # CRITICAL: Verify subscription status is valid
            if stripe_subscription.status not in ['active', 'trialing', 'past_due']:
                print(f"Subscription status invalid: {stripe_subscription.status}")
                return ResponseBuilder.error('validation', {
                    'message': f'Subscription status invalid: {stripe_subscription.status}'
                })
            
            is_trial = stripe_subscription.metadata.get('is_trial', 'false') == 'true' if stripe_subscription.metadata else False
            
            # Try to find plan by stripe price ID first (most reliable)
            price_id = stripe_subscription.items.data[0].price.id if stripe_subscription.items.data else None
            if price_id:
                plan = Plan.objects.filter(stripe_price_id=price_id).first()
                if plan:
                    # Found plan by price ID - use it
                    pass
                elif not is_trial:
                    # Not a trial and price not found - try metadata
                    plan_id = stripe_subscription.metadata.get('plan_id') if stripe_subscription.metadata else None
                    if plan_id:
                        plan = Plan.objects.get(uuid=plan_id)
                    else:
                        return ResponseBuilder.error('validation', {'message': 'Plan not found for price ID'})
                else:
                    # Trial but price not found - this shouldn't happen, but fallback to Basic
                    try:
                        plan = Plan.objects.get(name='basic')
                    except Plan.DoesNotExist:
                        return ResponseBuilder.error('validation', {'message': 'Plan not found for price ID and Basic plan not found'})
            else:
                # No price ID - try metadata
                plan_id = stripe_subscription.metadata.get('plan_id') if stripe_subscription.metadata else None
                if plan_id:
                    plan = Plan.objects.get(uuid=plan_id)
                else:
                    return ResponseBuilder.error('validation', {'message': 'Plan information not found'})

            # Check if subscription is in trial period
            trial_end = stripe_subscription.trial_end
            is_in_trial = trial_end and datetime.fromtimestamp(trial_end, tz=timezone.utc) > timezone.now()
            is_trial_expired = trial_end and datetime.fromtimestamp(trial_end, tz=timezone.utc) <= timezone.now()
            
            # Determine actual plan - if trial, use Basic plan for quota but keep original plan reference
            actual_plan = plan
            quota_plan_name = plan.name
            
            # If trial ended and was set to auto-convert to Basic (from Enterprise trial)
            if not is_in_trial and is_trial and stripe_subscription.metadata.get('trial_plan') == 'enterprise':
                # Auto-convert Enterprise trial to Basic plan
                try:
                    basic_plan = Plan.objects.get(name='basic')
                    actual_plan = basic_plan
                    quota_plan_name = 'basic'
                except Plan.DoesNotExist:
                    pass
            
            # If still in trial and trial_plan is enterprise, use Enterprise plan
            if is_in_trial and stripe_subscription.metadata.get('trial_plan') == 'enterprise':
                try:
                    enterprise_plan = Plan.objects.get(name='enterprise')
                    actual_plan = enterprise_plan
                    quota_plan_name = 'enterprise'
                except Plan.DoesNotExist:
                    pass

            # Check for existing subscription with same Stripe subscription ID (idempotency)
            existing_by_stripe_id = Subscription.objects.filter(
                stripe_subscription_id=stripe_subscription.id
            ).first()
            
            if existing_by_stripe_id:
                # Already processed - update if needed
                subscription = existing_by_stripe_id
                subscription.status = 'trialing' if is_in_trial else 'active'
                
                # CRITICAL: Preserve Enterprise plan during trial if it's already set
                # Only update plan if trial ended or if subscription doesn't have Enterprise plan
                if is_in_trial and subscription.plan and subscription.plan.name == 'enterprise' and subscription.is_trial:
                    # Keep Enterprise plan during trial - don't overwrite
                    actual_plan = subscription.plan
                    quota_plan_name = 'enterprise'
                else:
                    # Update plan (trial ended or not Enterprise trial)
                    subscription.plan = actual_plan
                
                subscription.stripe_customer_id = stripe_subscription.customer
                subscription.is_trial = is_in_trial
                subscription.is_trial_expired = is_trial_expired
                # Update payment method if available
                if hasattr(stripe_subscription, 'default_payment_method') and stripe_subscription.default_payment_method:
                    if isinstance(stripe_subscription.default_payment_method, str):
                        subscription.stripe_payment_method = stripe_subscription.default_payment_method
                    else:
                        subscription.stripe_payment_method = stripe_subscription.default_payment_method.id
                if trial_end:
                    subscription.end_date = datetime.fromtimestamp(trial_end, tz=timezone.utc)
                subscription.save()
            else:
                # Update or create subscription with database lock
                subscription, created = Subscription.objects.select_for_update().get_or_create(
                    user=user,
                    defaults={
                        'status': 'trialing' if is_in_trial else 'active',
                        'plan': actual_plan,
                        'start_date': timezone.now(),
                        'stripe_subscription_id': stripe_subscription.id,
                        'stripe_customer_id': stripe_subscription.customer,
                        'is_trial': is_in_trial,
                        'is_trial_expired': is_trial_expired,
                        'end_date': datetime.fromtimestamp(trial_end, tz=timezone.utc) if trial_end else None
                    }
                )

                if not created:
                    subscription.status = 'trialing' if is_in_trial else 'active'
                    
                    # CRITICAL: Preserve Enterprise plan during trial if it's already set
                    if is_in_trial and subscription.plan and subscription.plan.name == 'enterprise' and subscription.is_trial:
                        # Keep Enterprise plan during trial - don't overwrite
                        actual_plan = subscription.plan
                        quota_plan_name = 'enterprise'
                    else:
                        subscription.plan = actual_plan
                    
                    subscription.stripe_subscription_id = stripe_subscription.id
                    subscription.stripe_customer_id = stripe_subscription.customer
                    subscription.is_trial = is_in_trial
                    subscription.is_trial_expired = is_trial_expired
                    # Update payment method if available
                    if hasattr(stripe_subscription, 'default_payment_method') and stripe_subscription.default_payment_method:
                        if isinstance(stripe_subscription.default_payment_method, str):
                            subscription.stripe_payment_method = stripe_subscription.default_payment_method
                        else:
                            subscription.stripe_payment_method = stripe_subscription.default_payment_method.id
                    if trial_end:
                        subscription.end_date = datetime.fromtimestamp(trial_end, tz=timezone.utc)
                    subscription.start_date = timezone.now()
                    subscription.save()

            # Create or update quota
            BillingService._create_quota_for_subscription(subscription, quota_plan_name)

            serializer = SubscriptionSerializer(subscription)
            return ResponseBuilder.success('subscription_activated', serializer.data)
        except Exception:
            print(f"BillingService._process_subscription_from_stripe error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error')

    @staticmethod
    @transaction.atomic
    def update_subscription(data, user):
        """Update subscription (upgrade/downgrade)"""
        try:
            from .serializers import SubscriptionUpdateSerializer
            serializer = SubscriptionUpdateSerializer(data=data)
            if not serializer.is_valid():
                return ResponseBuilder.error('validation', serializer.errors)
            
            validated_data = serializer.validated_data
            plan_name = validated_data.get('plan_name')
            is_upgrade = validated_data.get('is_upgrade', False)
            quantity = validated_data.get('quantity', 1)
            
            # Get user's subscription
            try:
                subscription = Subscription.objects.select_for_update().get(user=user)
            except Subscription.DoesNotExist:
                return ResponseBuilder.error('not_found', {'message': 'No active subscription found'})
            
            if not subscription.stripe_subscription_id:
                return ResponseBuilder.error('validation', {'message': 'Subscription not linked to Stripe'})
            
            # Get target plan from database
            try:
                target_plan = Plan.objects.get(name=plan_name, is_active=True)
            except Plan.DoesNotExist:
                return ResponseBuilder.error('not_found', {'plan': f'Plan "{plan_name}" not found'})
            
            # Block Enterprise plan from self-checkout
            if not target_plan.is_self_checkout_allowed:
                return ResponseBuilder.error('validation', {
                    'plan': 'This plan is only available through sales. Please contact us for Enterprise pricing.'
                })
            
            # For Pro plan, validate minimum users
            if target_plan.name == 'pro':
                if quantity < target_plan.min_users:
                    return ResponseBuilder.error('validation', {
                        'quantity': f'Pro plan requires a minimum of {target_plan.min_users} users'
                    })
            
            # Search Stripe for product by metadata.plan_name
            try:
                products = stripe.Product.search(
                    query=f'metadata["plan_name"]:"{plan_name}"'
                )
                
                if not products.data:
                    return ResponseBuilder.error('not_found', {
                        'message': f'Stripe product not found for plan: {plan_name}'
                    })
                
                stripe_product = products.data[0]
                
                # Get price from product's default_price
                if stripe_product.default_price:
                    if isinstance(stripe_product.default_price, str):
                        stripe_price_id = stripe_product.default_price
                    else:
                        stripe_price_id = stripe_product.default_price.id
                else:
                    # Fallback: search for active prices for this product
                    prices = stripe.Price.search(
                        query=f'product:"{stripe_product.id}" AND active:"true"'
                    )
                    if not prices.data:
                        return ResponseBuilder.error('server_error', {
                            'message': f'No active price found for Stripe product: {plan_name}'
                        })
                    stripe_price_id = prices.data[0].id
                    
            except stripe.error.StripeError as e:
                return ResponseBuilder.error('server_error', {
                    'message': f'Error searching Stripe products: {str(e)}'
                })
            
            # Retrieve current Stripe subscription
            try:
                stripe_subscription = stripe.Subscription.retrieve(subscription.stripe_subscription_id)
            except stripe.error.StripeError as e:
                return ResponseBuilder.error('server_error', {
                    'message': f'Error retrieving Stripe subscription: {str(e)}'
                })
            
            # Get subscription items - items is a property that contains a list-like object
            subscription_items = []
            if hasattr(stripe_subscription, 'items'):
                items_obj = stripe_subscription.items
                # Check if items has a 'data' attribute (list object)
                if hasattr(items_obj, 'data'):
                    subscription_items = items_obj.data
                # If items is directly iterable (list)
                elif hasattr(items_obj, '__iter__') and not isinstance(items_obj, str):
                    subscription_items = list(items_obj)
            
            # Check if already on this plan
            if subscription_items and len(subscription_items) > 0:
                first_item = subscription_items[0]
                current_price_id = None
                if hasattr(first_item, 'price'):
                    if hasattr(first_item.price, 'id'):
                        current_price_id = first_item.price.id
                    elif isinstance(first_item.price, str):
                        current_price_id = first_item.price
                
                if current_price_id and current_price_id == stripe_price_id:
                    return ResponseBuilder.error('validation', {
                        'message': 'Already subscribed to this plan'
                    })
            
            # Prevent updates during Enterprise trial
            if subscription.is_trial and subscription.plan and subscription.plan.name == 'enterprise':
                return ResponseBuilder.error('validation', {
                    'message': 'Cannot update subscription during Enterprise trial. Please wait until trial ends.'
                })
            
            # Update Stripe subscription
            try:
                if not subscription_items or len(subscription_items) == 0:
                    return ResponseBuilder.error('server_error', {
                        'message': 'No subscription items found in Stripe subscription'
                    })
                
                first_item = subscription_items[0]
                subscription_item_id = first_item.id if hasattr(first_item, 'id') else None
                
                if not subscription_item_id:
                    return ResponseBuilder.error('server_error', {
                        'message': 'Could not retrieve subscription item ID'
                    })
                
                update_params = {
                    'proration_behavior': 'always_invoice' if is_upgrade else 'create_prorations',
                    'billing_cycle_anchor': 'now' if is_upgrade else 'unchanged',
                    'expand': ['latest_invoice.payment_intent'],
                    'metadata': {
                        'plan_name': plan_name,
                        'seats': str(quantity)
                    },
                    'items': [{
                        'id': subscription_item_id,
                        'price': stripe_price_id,
                        'quantity': quantity
                    }]
                }
                
                updated_subscription = stripe.Subscription.update(
                    subscription.stripe_subscription_id,
                    **update_params
                )
                
                # Update local subscription
                subscription.plan = target_plan
                subscription.status = updated_subscription.status
                
                # Update dates
                if updated_subscription.current_period_start:
                    subscription.start_date = datetime.fromtimestamp(
                        updated_subscription.current_period_start, tz=timezone.utc
                    )
                if updated_subscription.current_period_end:
                    subscription.end_date = datetime.fromtimestamp(
                        updated_subscription.current_period_end, tz=timezone.utc
                    )
                
                subscription.save()
                
                # Update quota
                BillingService._create_quota_for_subscription(subscription, plan_name)
                
                return ResponseBuilder.success('subscription_updated', {
                    'subscription': SubscriptionSerializer(subscription).data
                })
                
            except stripe.error.StripeError as e:
                return ResponseBuilder.error('server_error', {
                    'message': f'Error updating Stripe subscription: {str(e)}'
                })
                
        except Exception:
            print(f"BillingService.update_subscription error: {traceback.format_exc()}")
            return ResponseBuilder.error('server_error')

    @staticmethod
    def _create_quota_for_subscription(subscription, plan_name):
        """Create or update quota for a subscription"""
        # Get plan to retrieve quota limits
        try:
            plan = Plan.objects.get(name=plan_name)
            storage = plan.storage_allocated
            active_projects = plan.active_projects_allocated
            is_monthly = plan.active_projects_is_monthly
            admin_users = plan.admin_users_allocated
        except Plan.DoesNotExist:
            # Fallback to basic plan if plan not found
            plan = Plan.objects.filter(name='basic').first()
            if plan:
                storage = plan.storage_allocated
                active_projects = plan.active_projects_allocated
                is_monthly = plan.active_projects_is_monthly
                admin_users = plan.admin_users_allocated
            else:
                # If no plans exist, use defaults
                storage = 2147483648  # 2GB
                active_projects = '5'
                is_monthly = True
                admin_users = '1'
        
        quota, created = Quota.objects.get_or_create(
            subscription=subscription,
            defaults={
                'storage_allocated': storage,
                'active_projects_allocated': str(active_projects),
                'active_projects_is_monthly': is_monthly,
                'admin_users_allocated': str(admin_users)
            }
        )
        
        if not created:
            # Update quota if plan changed
            quota.storage_allocated = storage
            quota.active_projects_allocated = str(active_projects)
            quota.active_projects_is_monthly = is_monthly
            quota.admin_users_allocated = str(admin_users)
            quota.save()
        
        return quota

    @staticmethod
    @transaction.atomic
    def handle_stripe_webhook(event):
        """Handle Stripe webhook events - PRIMARY source of truth for payment processing"""
        try:
            event_type = event['type']
            data = event['data']['object']
            event_id = event.get('id')  # For idempotency tracking

            if event_type == 'checkout.session.completed':
                # CRITICAL: Verify payment status before processing
                payment_status = data.get('payment_status')
                if payment_status != 'paid':
                    print(f"Checkout session completed but payment not paid. Status: {payment_status}")
                    return False
                
                # Payment successful
                customer_id = data.get('customer')
                subscription_id = data.get('subscription')
                metadata = data.get('metadata', {})
                user_id = metadata.get('user_id')
                
                if not user_id:
                    print(f"No user_id in checkout session metadata: {data.get('id')}")
                    return False
                
                from apps.users.models import User
                try:
                    user = User.objects.get(uuid=user_id)
                    
                    # Check for duplicate processing (idempotency)
                    if subscription_id:
                        existing = Subscription.objects.filter(
                            stripe_subscription_id=subscription_id
                        ).first()
                        if existing:
                            # If subscription already exists with Enterprise trial, skip processing
                            # This prevents webhook from overwriting Enterprise plan during trial
                            if existing.is_trial and existing.plan and existing.plan.name == 'enterprise':
                                print(f"Subscription already exists with Enterprise trial, skipping webhook processing: {subscription_id}")
                                return True
                            if existing.status in ['active', 'trialing']:
                                print(f"Subscription already processed: {subscription_id}")
                                return True
                    
                    if subscription_id:
                        # It's a subscription
                        stripe_subscription = stripe.Subscription.retrieve(subscription_id)
                        BillingService._process_subscription_from_stripe(stripe_subscription, user)
                        
                        # Send payment successful email via webhook
                        try:
                            subscription = Subscription.objects.filter(
                                stripe_subscription_id=subscription_id
                            ).first()
                            if subscription and subscription.plan:
                                from apps.common.email_utils import send_payment_successful_email
                                plan_name = subscription.plan.display_name
                                plan_price = float(subscription.plan.price)
                                send_payment_successful_email(user, plan_name, plan_price)
                        except Exception as e:
                            print(f"Failed to send payment success email: {str(e)}")
                    else:
                        # One-time payment - verify checkout session
                        checkout_session_id = data.get('id')
                        BillingService.process_payment(checkout_session_id, user)
                except User.DoesNotExist:
                    print(f"User not found: {user_id}")
                    return False

            elif event_type == 'customer.subscription.updated':
                # Subscription updated
                subscription_id = data.get('id')
                customer_id = data.get('customer')
                status = data.get('status')
                trial_end = data.get('trial_end')
                
                try:
                    # Use select_for_update to prevent race conditions
                    subscription = Subscription.objects.select_for_update().get(
                        stripe_subscription_id=subscription_id
                    )
                    
                    # CRITICAL: Skip processing if subscription was just created with Enterprise trial
                    # This prevents webhook from overwriting Enterprise plan during trial setup
                    if subscription.is_trial and subscription.plan and subscription.plan.name == 'enterprise':
                        # Check if trial actually ended
                        if trial_end:
                            trial_end_dt = datetime.fromtimestamp(trial_end, tz=timezone.utc)
                            # Only process if trial actually ended (not just subscription update)
                            if trial_end_dt <= timezone.now():
                                # Trial ended - mark as expired and convert Enterprise trial to Basic
                                subscription.is_trial_expired = True
                                subscription.is_trial = False
                                subscription.end_date = trial_end_dt
                                try:
                                    basic_plan = Plan.objects.get(name='basic')
                                    subscription.plan = basic_plan
                                    # Update quota to Basic plan
                                    BillingService._create_quota_for_subscription(subscription, 'basic')
                                    print(f"Trial expired and converted to Basic: {subscription_id}")
                                except Plan.DoesNotExist:
                                    print(f"Basic plan not found for trial conversion")
                            else:
                                # Trial still active - preserve Enterprise plan, just update status if needed
                                print(f"Trial still active, preserving Enterprise plan: {subscription_id}")
                                subscription.status = 'trialing' if status == 'trialing' else subscription.status
                                subscription.save()
                                return True
                        else:
                            # No trial_end means trial hasn't started or already ended - preserve Enterprise if in trial
                            if subscription.is_trial:
                                print(f"No trial_end in update, preserving Enterprise trial: {subscription_id}")
                                subscription.status = 'trialing' if status == 'trialing' else subscription.status
                                subscription.save()
                                return True  # Skip further processing
                    # Check if trial ended and needs auto-conversion to Basic (for non-Enterprise trials)
                    elif trial_end:
                        trial_end_dt = datetime.fromtimestamp(trial_end, tz=timezone.utc)
                        if trial_end_dt <= timezone.now() and subscription.is_trial:
                            # Trial ended - mark as expired and convert to Basic
                            subscription.is_trial_expired = True
                            subscription.is_trial = False
                            subscription.end_date = trial_end_dt
                            try:
                                basic_plan = Plan.objects.get(name='basic')
                                subscription.plan = basic_plan
                                # Update quota to Basic plan
                                BillingService._create_quota_for_subscription(subscription, 'basic')
                            except Plan.DoesNotExist:
                                print(f"Basic plan not found for trial conversion")
                    
                    # Map Stripe status to our status
                    status_mapping = {
                        'active': 'active',
                        'trialing': 'trialing',
                        'past_due': 'past_due',
                        'canceled': 'cancelled',
                        'unpaid': 'past_due',
                        'incomplete': 'inactive',
                        'incomplete_expired': 'cancelled'
                    }
                    mapped_status = status_mapping.get(status, 'inactive')
                    
                    subscription.status = mapped_status
                    if status == 'canceled':
                        subscription.cancelled_at = timezone.now()
                    elif status == 'active' and subscription.is_trial and trial_end:
                        # Trial ended, subscription is now active
                        trial_end_dt = datetime.fromtimestamp(trial_end, tz=timezone.utc)
                        if trial_end_dt <= timezone.now():
                            subscription.is_trial_expired = True
                            subscription.end_date = trial_end_dt
                        subscription.is_trial = False
                    
                    subscription.save()
                except Subscription.DoesNotExist:
                    print(f"Subscription not found: {subscription_id}")
                    # Try to create from Stripe subscription if user can be found
                    try:
                        stripe_subscription = stripe.Subscription.retrieve(subscription_id)
                        customer_id = stripe_subscription.customer
                        # Try to find user by customer ID
                        user_subscription = Subscription.objects.filter(
                            stripe_customer_id=customer_id
                        ).first()
                        if user_subscription:
                            BillingService._process_subscription_from_stripe(
                                stripe_subscription, user_subscription.user
                            )
                    except Exception as e:
                        print(f"Failed to process subscription update: {str(e)}")

            elif event_type == 'customer.subscription.deleted':
                # Subscription cancelled
                subscription_id = data.get('id')
                try:
                    subscription = Subscription.objects.select_for_update().get(
                        stripe_subscription_id=subscription_id
                    )
                    subscription.status = 'cancelled'
                    subscription.cancelled_at = timezone.now()
                    subscription.save()
                except Subscription.DoesNotExist:
                    print(f"Subscription not found: {subscription_id}")

            elif event_type == 'invoice.payment_failed':
                # Payment failed - mark subscription as past_due
                subscription_id = data.get('subscription')
                if subscription_id:
                    try:
                        subscription = Subscription.objects.select_for_update().get(
                            stripe_subscription_id=subscription_id
                        )
                        subscription.status = 'past_due'
                        subscription.save()
                        
                        # Send payment failed email
                        try:
                            from apps.common.email_utils import send_payment_failed_email
                            plan_name = subscription.plan.display_name if subscription.plan else 'Subscription'
                            send_payment_failed_email(subscription.user, plan_name)
                        except Exception as e:
                            print(f"Failed to send payment failed email: {str(e)}")
                        
                        print(f"Payment failed for subscription: {subscription_id}")
                    except Subscription.DoesNotExist:
                        print(f"Subscription not found: {subscription_id}")

            elif event_type == 'invoice.payment_succeeded':
                # Payment succeeded after failure - reactivate subscription
                # Also handles first payment after trial (trial conversion)
                subscription_id = data.get('subscription')
                billing_reason = data.get('billing_reason')  # e.g., 'subscription_create', 'subscription_trial', 'subscription_cycle'
                
                if subscription_id:
                    try:
                        subscription = Subscription.objects.select_for_update().get(
                            stripe_subscription_id=subscription_id
                        )
                        
                        was_trial = subscription.is_trial
                        was_past_due = subscription.status == 'past_due'
                        
                        # CRITICAL: Skip trial conversion for trial setup invoices
                        # Stripe sends invoice.payment_succeeded for $0 trial invoices with billing_reason='subscription_create' or 'subscription_trial'
                        if billing_reason in ['subscription_create', 'subscription_trial']:
                            print(f"Skipping trial conversion for trial setup invoice. Billing reason: {billing_reason}, subscription: {subscription_id}")
                        # Check if this is first payment after trial (trial conversion)
                        # Only convert if trial actually ended (not just because payment succeeded)
                        elif subscription.is_trial and subscription.plan and subscription.plan.name == 'enterprise':
                            # Retrieve Stripe subscription to check actual trial_end
                            try:
                                stripe_subscription = stripe.Subscription.retrieve(subscription_id)
                                trial_end = stripe_subscription.trial_end
                                
                                # Only convert if trial actually ended in Stripe
                                if trial_end:
                                    trial_end_dt = datetime.fromtimestamp(trial_end, tz=timezone.utc)
                                    if trial_end_dt <= timezone.now():
                                        # Trial ended - mark as expired and convert Enterprise trial to Basic
                                        subscription.is_trial_expired = True
                                        subscription.is_trial = False
                                        subscription.end_date = trial_end_dt
                                        try:
                                            basic_plan = Plan.objects.get(name='basic')
                                            subscription.plan = basic_plan
                                            # Update quota to Basic plan
                                            BillingService._create_quota_for_subscription(subscription, 'basic')
                                            
                                            # Send trial converted email
                                            try:
                                                from apps.common.email_utils import send_trial_converted_email
                                                send_trial_converted_email(subscription.user)
                                            except Exception as e:
                                                print(f"Failed to send trial converted email: {str(e)}")
                                            
                                            print(f"Trial converted to Basic plan: {subscription_id}")
                                        except Plan.DoesNotExist:
                                            print(f"Basic plan not found for trial conversion")
                                    else:
                                        print(f"Trial not ended yet. Trial ends: {trial_end_dt}, subscription: {subscription_id}")
                                else:
                                    print(f"No trial_end in Stripe subscription, skipping conversion: {subscription_id}")
                            except stripe.error.StripeError as e:
                                print(f"Error retrieving Stripe subscription for trial check: {str(e)}")
                        
                        if subscription.status == 'past_due':
                            subscription.status = 'active'
                            subscription.save()
                            
                            # Send payment successful email (reactivation after failure)
                            try:
                                from apps.common.email_utils import send_payment_successful_email
                                plan_name = subscription.plan.display_name if subscription.plan else 'Subscription'
                                plan_price = float(subscription.plan.price) if subscription.plan else 0
                                send_payment_successful_email(subscription.user, plan_name, plan_price)
                            except Exception as e:
                                print(f"Failed to send payment success email: {str(e)}")
                            
                            print(f"Payment succeeded, subscription reactivated: {subscription_id}")
                        elif subscription.status != 'active':
                            subscription.status = 'active'
                            subscription.save()
                            
                            # Send payment successful email (new subscription or first payment)
                            if not was_trial and not was_past_due:
                                try:
                                    from apps.common.email_utils import send_payment_successful_email
                                    plan_name = subscription.plan.display_name if subscription.plan else 'Subscription'
                                    plan_price = float(subscription.plan.price) if subscription.plan else 0
                                    send_payment_successful_email(subscription.user, plan_name, plan_price)
                                except Exception as e:
                                    print(f"Failed to send payment success email: {str(e)}")
                    except Subscription.DoesNotExist:
                        print(f"Subscription not found: {subscription_id}")

            elif event_type == 'customer.subscription.trial_will_end':
                # Trial ending soon - send notification email
                subscription_id = data.get('id')
                trial_end = data.get('trial_end')
                try:
                    subscription = Subscription.objects.get(stripe_subscription_id=subscription_id)
                    
                    # Calculate days remaining
                    if trial_end:
                        from datetime import datetime
                        trial_end_dt = datetime.fromtimestamp(trial_end, tz=timezone.utc)
                        days_remaining = (trial_end_dt - timezone.now()).days
                        days_remaining = max(1, days_remaining)  # At least 1 day
                    else:
                        days_remaining = 3  # Default to 3 days if not specified
                    
                    # Send trial ending email
                    try:
                        from apps.common.email_utils import send_trial_ending_email
                        plan_name = subscription.plan.display_name if subscription.plan else 'Trial'
                        send_trial_ending_email(subscription.user, plan_name, days_remaining)
                    except Exception as e:
                        print(f"Failed to send trial ending email: {str(e)}")
                    
                    print(f"Trial ending soon for subscription: {subscription_id}, user: {subscription.user.email}")
                except Subscription.DoesNotExist:
                    print(f"Subscription not found: {subscription_id}")

            return True
        except Exception:
            print(f"BillingService.handle_stripe_webhook error: {traceback.format_exc()}")
            return False

