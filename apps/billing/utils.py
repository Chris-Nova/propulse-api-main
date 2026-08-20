from apps.billing.models import Subscription, Quota
from apps.common.response_builder import ResponseBuilder
from django.db import transaction


def get_user_subscription(user):
    """Get user's subscription or return None"""
    try:
        return Subscription.objects.get(user=user)
    except Subscription.DoesNotExist:
        return None


def check_subscription_active(user):
    """Check if user has an active subscription (including trial)"""
    subscription = get_user_subscription(user)
    
    if not subscription or not subscription.plan:
        return False, 'No active subscription plan'
    
    # Allow both active and trialing status
    if subscription.status not in ['active', 'trialing']:
        return False, 'Subscription is not active'
    
    return True, None


def check_feature_access(user, feature_name):
    """Check if user's plan supports a specific feature"""
    subscription = get_user_subscription(user)
    
    if not subscription or not subscription.plan:
        return False
    
    plan_features = subscription.plan.features
    feature = plan_features.get(feature_name)
    
    if feature and feature.get('supported', False):
        return True
    
    return False


def check_storage_quota(user, file_size):
    """Check if user has enough storage quota"""
    subscription = get_user_subscription(user)
    
    if not subscription or not subscription.plan:
        return False, 'No active subscription plan'
    
    if not hasattr(subscription, 'quota'):
        return False, 'Quota not found'
    
    quota = subscription.quota
    available_storage = quota.storage_allocated - quota.storage_used
    
    if file_size > available_storage:
        return False, 'Insufficient storage space'
    
    return True, None


def check_project_quota(user):
    """Check if user can create more projects"""
    subscription = get_user_subscription(user)
    
    if not subscription or not subscription.plan:
        return False, 'No active subscription plan'
    
    if not hasattr(subscription, 'quota'):
        return False, 'Quota not found'
    
    quota = subscription.quota
    
    if not quota.can_create_project():
        return False, 'Project limit reached'
    
    return True, None


def has_active_subscription(user):
    """Check if user has an active subscription (including trial)"""
    is_active, _ = check_subscription_active(user)
    return is_active


def increment_storage_usage(user, file_size):
    """Increment storage usage when a file is uploaded"""
    from django.db import transaction
    
    try:
        with transaction.atomic():
            subscription = Subscription.objects.select_for_update().get(user=user)
            
            if not subscription.plan:
                return False, 'No active subscription plan'
            
            if not hasattr(subscription, 'quota'):
                return False, 'Quota not found'
            
            quota = subscription.quota
            quota.storage_used += file_size
            quota.save(update_fields=['storage_used'])
            
            return True, None
    except Subscription.DoesNotExist:
        return False, 'No subscription found'
    except Exception as e:
        return False, str(e)


def decrement_storage_usage(user, file_size):
    """Decrement storage usage when a file is deleted"""
    from django.db import transaction
    
    try:
        with transaction.atomic():
            subscription = Subscription.objects.select_for_update().get(user=user)
            
            if not subscription.plan:
                return False, 'No active subscription plan'
            
            if not hasattr(subscription, 'quota'):
                return False, 'Quota not found'
            
            quota = subscription.quota
            # Don't allow negative storage_used
            quota.storage_used = max(0, quota.storage_used - file_size)
            quota.save(update_fields=['storage_used'])
            
            return True, None
    except Subscription.DoesNotExist:
        return False, 'No subscription found'
    except Exception as e:
        return False, str(e)


def check_admin_user_quota(user):
    """Check if user can add more admin users"""
    subscription = get_user_subscription(user)
    
    if not subscription or not subscription.plan:
        return False, 'No active subscription plan'
    
    if not hasattr(subscription, 'quota'):
        return False, 'Quota not found'
    
    quota = subscription.quota
    
    # Check if unlimited
    if quota.admin_users_allocated == 'unlimited':
        return True, None
    
    allocated = int(quota.admin_users_allocated)
    
    # Check if quota is exceeded
    if quota.admin_users_used >= allocated:
        return False, 'Admin user limit reached'
    
    return True, None


@transaction.atomic
def increment_admin_user_usage(user):
    """Increment admin user usage when an admin is added"""
    try:
        subscription = Subscription.objects.select_for_update().get(user=user)
        
        if not subscription.plan:
            return False, 'No active subscription plan'
        
        if not hasattr(subscription, 'quota'):
            return False, 'Quota not found'
        
        quota = subscription.quota
        quota.admin_users_used += 1
        quota.save(update_fields=['admin_users_used'])
        
        return True, None
    except Subscription.DoesNotExist:
        return False, 'No subscription found'
    except Exception as e:
        return False, str(e)


@transaction.atomic
def decrement_admin_user_usage(user):
    """Decrement admin user usage when an admin is removed"""
    try:
        subscription = Subscription.objects.select_for_update().get(user=user)
        
        if not subscription.plan:
            return False, 'No active subscription plan'
        
        if not hasattr(subscription, 'quota'):
            return False, 'Quota not found'
        
        quota = subscription.quota
        # Don't allow negative admin_users_used
        quota.admin_users_used = max(0, quota.admin_users_used - 1)
        quota.save(update_fields=['admin_users_used'])
        
        return True, None
    except Subscription.DoesNotExist:
        return False, 'No subscription found'
    except Exception as e:
        return False, str(e)


def check_enterprise_access(user):
    """Check if user has Enterprise plan access"""
    subscription = get_user_subscription(user)
    
    if not subscription or not subscription.plan:
        return False, 'No active subscription plan'
    
    # Check if subscription is active
    if subscription.status not in ['active', 'trialing']:
        return False, 'Subscription is not active'
    
    # Check if plan is Enterprise
    if subscription.plan.name != 'enterprise':
        return False, 'Enterprise plan is required for this feature'
    
    return True, None

