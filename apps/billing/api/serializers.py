from rest_framework import serializers
from ..models import Plan, Subscription, Quota


class PlanSerializer(serializers.ModelSerializer):
    """Serializer for Plan model"""
    id = serializers.UUIDField(source='uuid', read_only=True)
    price = serializers.DecimalField(max_digits=10, decimal_places=2, coerce_to_string=False)
    features = serializers.SerializerMethodField()

    class Meta:
        model = Plan
        fields = [
            'id', 'name', 'display_name', 'price', 'billing_unit', 'features',
            'stripe_price_id', 'stripe_product_id', 'is_active'
        ]
        read_only_fields = ['id']
    
    def get_features(self, obj):
        """Reorder features to match expected order"""
        if not obj.features:
            return {}
        
        # Define the expected order for each plan
        feature_order = {
            'basic': [
                'active_projects', 'archived_projects', 'milestone_tracking',
                'client_project_view', 'client_updates', 'activity_logs',
                'storage', 'users', 'support', 'team_chat',
                'role_based_permissions', 'cross_platform_messaging',
                'mentions_and_notifications', 'client_approval_workflow',
                'workspace', 'white_labeling', 'api_access',
                'onboarding_and_data_migration', 'account_manager'
            ],
            'pro': [
                'active_projects', 'archived_projects', 'milestone_tracking',
                'client_project_view', 'client_updates', 'activity_logs',
                'storage', 'users', 'support', 'team_chat',
                'role_based_permissions', 'cross_platform_messaging',
                'mentions_and_notifications', 'client_approval_workflow',
                'workspace', 'white_labeling', 'api_access',
                'onboarding_and_data_migration', 'account_manager'
            ],
            'enterprise': [
                'active_projects', 'archived_projects', 'milestone_tracking',
                'client_project_view', 'client_updates', 'activity_logs',
                'storage', 'users', 'support', 'team_chat',
                'role_based_permissions', 'cross_platform_messaging',
                'mentions_and_notifications', 'client_approval_workflow',
                'workspace', 'white_labeling', 'api_access',
                'onboarding_and_data_migration', 'account_manager'
            ]
        }
        
        # Get the order for this plan
        order = feature_order.get(obj.name, [])
        
        # Reorder features according to the expected order
        ordered_features = {}
        for key in order:
            if key in obj.features:
                ordered_features[key] = obj.features[key]
        
        # Add any features that weren't in the order list (shouldn't happen, but just in case)
        for key, value in obj.features.items():
            if key not in ordered_features:
                ordered_features[key] = value
        
        return ordered_features


class QuotaSerializer(serializers.ModelSerializer):
    """Serializer for Quota model"""
    storage = serializers.SerializerMethodField()
    active_projects = serializers.SerializerMethodField()
    users = serializers.SerializerMethodField()

    class Meta:
        model = Quota
        fields = [
            'storage', 'active_projects', 'users'
        ]

    def get_storage(self, obj):
        return {
            'allocated': obj.storage_allocated,
            'used': obj.storage_used
        }

    def get_active_projects(self, obj):
        # Convert allocated to number if not "unlimited"
        allocated = obj.active_projects_allocated
        if allocated != 'unlimited':
            allocated = int(allocated)
        
        return {
            'allocated': allocated,
            'used': obj.active_projects_used,
            'is_monthly': obj.active_projects_is_monthly,
            'month_usage': obj.active_projects_month_usage
        }

    def get_users(self, obj):
        # Convert allocated to number if not "unlimited"
        allocated = obj.admin_users_allocated
        if allocated != 'unlimited':
            allocated = int(allocated)
        
        return {
            'admin': {
                'allocated': allocated,
                'used': obj.admin_users_used
            }
        }


class SubscriptionSerializer(serializers.ModelSerializer):
    """Serializer for Subscription model"""
    id = serializers.UUIDField(source='uuid', read_only=True)
    plan = PlanSerializer(read_only=True)
    quota = serializers.SerializerMethodField()

    class Meta:
        model = Subscription
        fields = [
            'id', 'status', 'plan', 'is_trial', 'is_trial_expired', 'start_date', 'end_date',
            'cancelled_at', 'quota', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_quota(self, obj):
        """Only return quota if user has an active plan"""
        if obj.plan and hasattr(obj, 'quota'):
            return QuotaSerializer(obj.quota).data
        return None


class PaymentIntentSerializer(serializers.Serializer):
    """Serializer for creating payment intent"""
    plan_id = serializers.UUIDField(required=False, help_text="UUID of the plan to subscribe to")
    plan_name = serializers.CharField(required=False, help_text="Plan name (basic, pro, enterprise) - alternative to plan_id")
    success_url = serializers.URLField(required=True, help_text="URL to redirect after successful payment")
    cancel_url = serializers.URLField(required=True, help_text="URL to redirect after cancelled payment")
    is_trial = serializers.BooleanField(required=False, default=False, help_text="Start with 30-day trial (auto-converts to Basic)")
    user_count = serializers.IntegerField(required=False, min_value=1, help_text="Number of users (required for Pro plan, minimum 2)")
    
    def validate(self, data):
        """Ensure either plan_id or plan_name is provided"""
        if not data.get('plan_id') and not data.get('plan_name'):
            raise serializers.ValidationError('Either plan_id or plan_name must be provided')
        return data


class PaymentIntentResponseSerializer(serializers.Serializer):
    """Serializer for payment intent response"""
    client_secret = serializers.CharField(help_text="Stripe client secret for checkout")
    payment_intent_id = serializers.CharField(help_text="Stripe payment intent ID")


class SubscriptionCreateSerializer(serializers.Serializer):
    """Serializer for creating subscription with trial after card collection"""
    customer_id = serializers.CharField(required=True, help_text="Stripe customer ID")
    payment_method = serializers.CharField(required=True, help_text="Stripe payment method ID from SetupIntent")
    plan_name = serializers.CharField(required=True, help_text="Plan name (basic, pro, enterprise)")
    quantity = serializers.IntegerField(required=False, min_value=1, default=1, help_text="Number of users/seats (for Pro plan)")


class SubscriptionUpdateSerializer(serializers.Serializer):
    """Serializer for updating subscription (upgrade/downgrade)"""
    plan_name = serializers.CharField(required=True, help_text="Plan name (basic, pro, enterprise) to upgrade/downgrade to")
    is_upgrade = serializers.BooleanField(required=False, default=False, help_text="Whether this is an upgrade (true) or downgrade (false)")
    quantity = serializers.IntegerField(required=False, min_value=1, default=1, help_text="Number of users/seats (for Pro plan)")

