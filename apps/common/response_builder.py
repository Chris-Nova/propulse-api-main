from .response_utils import (
    StandardResponseMessages, 
    StandardResponseCodes,
    success_response,
    error_response,
    created_response,
    validation_error_response,
    authentication_error_response,
)

class ServiceResponse:
    """Universal service response class for all services"""
    def __init__(self, success: bool, message: str, code: str, data=None, errors=None):
        self.success = success
        self.message = message
        self.code = code
        self.data = data
        self.errors = errors
    
    def to_response(self, status_code=None):
        """Convert to HTTP response - handles all conditional logic automatically"""
        if self.success:
            if 'REGISTRATION' in self.code or 'CREATED' in self.code:
                return created_response(
                    data=self.data,
                    message=self.message,
                    response_code=self.code
                )
            return success_response(
                data=self.data,
                message=self.message,
                response_code=self.code
            )
        
        if self.code == StandardResponseCodes.VALIDATION_ERROR:
            return validation_error_response(
                errors=self.errors or {},
                message=self.message,
                response_code=self.code
            )
        
        if self.code in [StandardResponseCodes.AUTHENTICATION_FAILED, StandardResponseCodes.INVALID_CREDENTIALS]:
            return authentication_error_response(
                message=self.message,
                response_code=self.code
            )
        
        # Use custom status code if provided, otherwise use default
        if status_code:
            return error_response(
                message=self.message,
                response_code=self.code,
                status_code=status_code,
                errors=self.errors
            )
        
        return error_response(
            message=self.message,
            response_code=self.code,
            errors=self.errors
        )

class ResponseBuilder:
    @staticmethod
    def success(response_type: str, data=None):
        """Build success response using only actually used constants from response_utils.py"""
        type_mapping = {
            'registration': (StandardResponseMessages.REGISTRATION_SUCCESSFUL, StandardResponseCodes.REGISTRATION_SUCCESSFUL),
            'login': (StandardResponseMessages.LOGIN_SUCCESSFUL, StandardResponseCodes.LOGIN_SUCCESSFUL),
            'logout': (StandardResponseMessages.LOGOUT_SUCCESSFUL, StandardResponseCodes.LOGOUT_SUCCESSFUL),
            'profile_retrieved': (StandardResponseMessages.PROFILE_RETRIEVED_SUCCESSFUL, StandardResponseCodes.PROFILE_RETRIEVED_SUCCESSFUL),
            'profile_updated': (StandardResponseMessages.PROFILE_UPDATED_SUCCESSFUL, StandardResponseCodes.PROFILE_UPDATED_SUCCESSFUL),
            'project_created': (StandardResponseMessages.PROJECT_CREATED_SUCCESSFUL, StandardResponseCodes.PROJECT_CREATED_SUCCESSFUL),
            'project_retrieved': (StandardResponseMessages.PROJECT_RETRIEVED_SUCCESSFUL, StandardResponseCodes.PROJECT_RETRIEVED_SUCCESSFUL),
            'project_updated': (StandardResponseMessages.PROJECT_UPDATED_SUCCESSFUL, StandardResponseCodes.PROJECT_UPDATED_SUCCESSFUL),
            'project_deleted': (StandardResponseMessages.PROJECT_DELETED_SUCCESSFUL, StandardResponseCodes.PROJECT_DELETED_SUCCESSFUL),
            'projects_retrieved': (StandardResponseMessages.PROJECTS_RETRIEVED_SUCCESSFUL, StandardResponseCodes.PROJECTS_RETRIEVED_SUCCESSFUL),
            '2fa_code_sent': (StandardResponseMessages.TWO_FA_CODE_SENT, StandardResponseCodes.TWO_FA_CODE_SENT),
            '2fa_verification_required': (StandardResponseMessages.TWO_FA_VERIFICATION_REQUIRED, StandardResponseCodes.TWO_FA_VERIFICATION_REQUIRED),
            '2fa_verified': (StandardResponseMessages.TWO_FA_VERIFIED, StandardResponseCodes.TWO_FA_VERIFIED),
            '2fa_enabled': (StandardResponseMessages.TWO_FA_ENABLED, StandardResponseCodes.TWO_FA_ENABLED),
            'notification_preferences_retrieved': (StandardResponseMessages.NOTIFICATION_PREFS_RETRIEVED, StandardResponseCodes.NOTIFICATION_PREFS_RETRIEVED),
            'notification_preferences_updated': (StandardResponseMessages.NOTIFICATION_PREFS_UPDATED, StandardResponseCodes.NOTIFICATION_PREFS_UPDATED),
            'google_signup': (StandardResponseMessages.GOOGLE_SIGNUP, StandardResponseCodes.GOOGLE_SIGNUP),
            'google_signin': (StandardResponseMessages.GOOGLE_SIGNIN, StandardResponseCodes.GOOGLE_SIGNIN),
            'email_verification_resent': (StandardResponseMessages.EMAIL_VERIFICATION_RESENT, StandardResponseCodes.EMAIL_VERIFICATION_RESENT),
            'email_verification': (StandardResponseMessages.EMAIL_VERIFICATION, StandardResponseCodes.EMAIL_VERIFICATION),
            'email_verification_successful': (StandardResponseMessages.EMAIL_VERIFICATION_SUCCESSFUL, StandardResponseCodes.EMAIL_VERIFICATION_SUCCESSFUL),
            'password_reset_otp_resent': (StandardResponseMessages.PASSWORD_RESET_OTP_RESENT, StandardResponseCodes.PASSWORD_RESET_OTP_RESENT),
            'password_reset_otp_sent': (StandardResponseMessages.PASSWORD_RESET_OTP_SENT, StandardResponseCodes.PASSWORD_RESET_OTP_SENT),
            'password_reset_confirmed': (StandardResponseMessages.PASSWORD_RESET_CONFIRMED, StandardResponseCodes.PASSWORD_RESET_CONFIRMED),
            'password_changed': (StandardResponseMessages.PASSWORD_CHANGED, StandardResponseCodes.PASSWORD_CHANGED),
            'company_created': (StandardResponseMessages.COMPANY_CREATED, StandardResponseCodes.COMPANY_CREATED),
            'waitlist_joined': (StandardResponseMessages.WAITLIST_JOINED, StandardResponseCodes.WAITLIST_JOINED),
            'team_invite_sent': (StandardResponseMessages.TEAM_INVITE_SENT, StandardResponseCodes.TEAM_INVITE_SENT),
            'team_invite_accepted': (StandardResponseMessages.TEAM_INVITE_ACCEPTED, StandardResponseCodes.TEAM_INVITE_ACCEPTED),
            'team_invites_retrieved': (StandardResponseMessages.TEAM_INVITES_RETRIEVED, StandardResponseCodes.TEAM_INVITES_RETRIEVED),
            'team_members_retrieved': (StandardResponseMessages.TEAM_MEMBERS_RETRIEVED, StandardResponseCodes.TEAM_MEMBERS_RETRIEVED),
            'team_member_updated': (StandardResponseMessages.TEAM_MEMBER_UPDATED, StandardResponseCodes.TEAM_MEMBER_UPDATED),
            'team_member_retrieved': (StandardResponseMessages.TEAM_MEMBER_RETRIEVED, StandardResponseCodes.TEAM_MEMBER_RETRIEVED),
            'team_member_removed': (StandardResponseMessages.TEAM_MEMBER_REMOVED, StandardResponseCodes.TEAM_MEMBER_REMOVED),
            'invite_details_fetched': (StandardResponseMessages.INVITE_DETAILS_FETCHED, StandardResponseCodes.INVITE_DETAILS_FETCHED),
            'team_invite_resent': (StandardResponseMessages.TEAM_INVITE_RESENT, StandardResponseCodes.TEAM_INVITE_RESENT),
            'team_invite_revoked': (StandardResponseMessages.TEAM_INVITE_REVOKED, StandardResponseCodes.TEAM_INVITE_REVOKED),
            'invite_message_sent': (StandardResponseMessages.INVITE_MESSAGE_SENT, StandardResponseCodes.INVITE_MESSAGE_SENT),
            "analytics_retrieved": (StandardResponseMessages.ANALYTICS_RETRIEVED_SUCCESSFUL, StandardResponseCodes.ANALYTICS_RETRIEVED_SUCCESSFUL),
            "analytics_refreshed": (StandardResponseMessages.ANALYTICS_REFRESHED_SUCCESSFUL, StandardResponseCodes.ANALYTICS_REFRESHED_SUCCESSFUL),
            "conversations_retrieved": (StandardResponseMessages.CONVERSATIONS_RETRIEVED, StandardResponseCodes.CONVERSATIONS_RETRIEVED),
            "direct_message_created": (StandardResponseMessages.DIRECT_MESSAGE_CREATED, StandardResponseCodes.DIRECT_MESSAGE_CREATED),
            "conversation_retrieved": (StandardResponseMessages.CONVERSATION_RETRIEVED, StandardResponseCodes.CONVERSATION_RETRIEVED),
            "project_room_created": (StandardResponseMessages.PROJECT_ROOM_CREATED, StandardResponseCodes.PROJECT_ROOM_CREATED),
            "messages_retrieved": (StandardResponseMessages.MESSAGES_RETRIEVED, StandardResponseCodes.MESSAGES_RETRIEVED),
            "message_sent": (StandardResponseMessages.MESSAGE_SENT, StandardResponseCodes.MESSAGE_SENT),
            "message_edited": (StandardResponseMessages.MESSAGE_EDITED, StandardResponseCodes.MESSAGE_EDITED),
            "message_deleted": (StandardResponseMessages.MESSAGE_DELETED, StandardResponseCodes.MESSAGE_DELETED),
            "message_replies_retrieved": (StandardResponseMessages.MESSAGE_REPLIES_RETRIEVED, StandardResponseCodes.MESSAGE_REPLIES_RETRIEVED),
            "messages_search_results": (StandardResponseMessages.MESSAGES_SEARCH_RESULTS, StandardResponseCodes.MESSAGES_SEARCH_RESULTS),
            "members_added": (StandardResponseMessages.MEMBERS_ADDED, StandardResponseCodes.MEMBERS_ADDED),
            "member_removed": (StandardResponseMessages.MEMBER_REMOVED, StandardResponseCodes.MEMBER_REMOVED),
            "conversation_marked_as_read": (StandardResponseMessages.CONVERSATION_MARKED_AS_READ, StandardResponseCodes.CONVERSATION_MARKED_AS_READ),
            "file_uploaded": (StandardResponseMessages.FILE_UPLOADED, StandardResponseCodes.FILE_UPLOADED),
            'document_uploaded': (StandardResponseMessages.DOCUMENT_UPLOADED, StandardResponseCodes.DOCUMENT_UPLOADED),
            'documents_retrieved': (StandardResponseMessages.DOCUMENTS_RETRIEVED, StandardResponseCodes.DOCUMENTS_RETRIEVED),
            'document_downloaded': (StandardResponseMessages.DOCUMENT_DOWNLOADED, StandardResponseCodes.DOCUMENT_DOWNLOADED),
            'subscription_retrieved': (StandardResponseMessages.SUBSCRIPTION_RETRIEVED, StandardResponseCodes.SUBSCRIPTION_RETRIEVED),
            'subscription_plans_retrieved': (StandardResponseMessages.SUBSCRIPTION_PLANS_RETRIEVED, StandardResponseCodes.SUBSCRIPTION_PLANS_RETRIEVED),
            'quota_retrieved': (StandardResponseMessages.QUOTA_RETRIEVED, StandardResponseCodes.QUOTA_RETRIEVED),
            'payment_intent_created': (StandardResponseMessages.PAYMENT_INTENT_CREATED, StandardResponseCodes.PAYMENT_INTENT_CREATED),
            'setup_intent_created': (StandardResponseMessages.SETUP_INTENT_CREATED, StandardResponseCodes.SETUP_INTENT_CREATED),
            'subscription_created': (StandardResponseMessages.SUBSCRIPTION_CREATED, StandardResponseCodes.SUBSCRIPTION_CREATED),
            'subscription_activated': (StandardResponseMessages.SUBSCRIPTION_ACTIVATED, StandardResponseCodes.SUBSCRIPTION_ACTIVATED),
            'subscription_updated': (StandardResponseMessages.SUBSCRIPTION_UPDATED, StandardResponseCodes.SUBSCRIPTION_UPDATED),
        }
        message, code = type_mapping.get(response_type, (StandardResponseMessages.SUCCESS_GENERIC, StandardResponseCodes.SUCCESS_GENERIC))
        return ServiceResponse(success=True, message=message, code=code, data=data)
    
    @staticmethod
    def error(response_type: str, errors=None):
        """Build error response using only actually used constants from response_utils.py"""
        type_mapping = {
            'validation': (StandardResponseMessages.VALIDATION_ERROR, StandardResponseCodes.VALIDATION_ERROR),
            'authentication': (StandardResponseMessages.AUTHENTICATION_ERROR, StandardResponseCodes.AUTHENTICATION_ERROR),
            'invalid_credentials': (StandardResponseMessages.INVALID_CREDENTIALS, StandardResponseCodes.INVALID_CREDENTIALS),
            'permission_denied': (StandardResponseMessages.PERMISSION_ERROR, StandardResponseCodes.PERMISSION_ERROR),
            'not_found': (StandardResponseMessages.NOT_FOUND_ERROR, StandardResponseCodes.NOT_FOUND_ERROR),
            'server_error': (StandardResponseMessages.SERVER_ERROR, StandardResponseCodes.SERVER_ERROR),
            'user_not_found': (StandardResponseMessages.USER_NOT_FOUND, StandardResponseCodes.USER_NOT_FOUND),
            'account_deactivated': (StandardResponseMessages.ACCOUNT_DEACTIVATED, StandardResponseCodes.ACCOUNT_DEACTIVATED),
            'expired': (StandardResponseMessages.EXPIRED, StandardResponseCodes.EXPIRED),
            'forbidden': (StandardResponseMessages.FORBIDDEN, StandardResponseCodes.FORBIDDEN),
            'invalid_code': (StandardResponseMessages.INVALID_CREDENTIALS, StandardResponseCodes.INVALID_CREDENTIALS),
            'google_token_invalid': (StandardResponseMessages.GOOGLE_TOKEN_INVALID, StandardResponseCodes.GOOGLE_TOKEN_INVALID),
            'email_required': (StandardResponseMessages.EMAIL_REQUIRED, StandardResponseCodes.EMAIL_REQUIRED),
            'request_required': (StandardResponseMessages.REQUEST_REQUIRED, StandardResponseCodes.REQUEST_REQUIRED),
            'email_already_verified': (StandardResponseMessages.EMAIL_ALREADY_VERIFIED, StandardResponseCodes.EMAIL_ALREADY_VERIFIED),
            'email_not_verified': (StandardResponseMessages.EMAIL_NOT_VERIFIED, StandardResponseCodes.EMAIL_NOT_VERIFIED),
            'resend_failed': (StandardResponseMessages.RESEND_FAILED, StandardResponseCodes.RESEND_FAILED),
            'email_verification_failed': (StandardResponseMessages.EMAIL_VERIFICATION_FAILED, StandardResponseCodes.EMAIL_VERIFICATION_FAILED),
            'password_reset_otp_resend_failed': (StandardResponseMessages.PASSWORD_RESET_OTP_RESEND_FAILED, StandardResponseCodes.PASSWORD_RESET_OTP_RESEND_FAILED),
            'password_reset_otp_failed': (StandardResponseMessages.PASSWORD_RESET_OTP_FAILED, StandardResponseCodes.PASSWORD_RESET_OTP_FAILED),
            'otp_verification_failed': (StandardResponseMessages.OTP_VERIFICATION_FAILED, StandardResponseCodes.OTP_VERIFICATION_FAILED),
            'no_password_set': (StandardResponseMessages.NO_PASSWORD_SET, StandardResponseCodes.NO_PASSWORD_SET),
            'incorrect_current_password': (StandardResponseMessages.INCORRECT_CURRENT_PASSWORD, StandardResponseCodes.INCORRECT_CURRENT_PASSWORD),
            'password_change_failed': (StandardResponseMessages.PASSWORD_CHANGE_FAILED, StandardResponseCodes.PASSWORD_CHANGE_FAILED),
            'company_already_exists': (StandardResponseMessages.COMPANY_ALREADY_EXISTS, StandardResponseCodes.COMPANY_ALREADY_EXISTS),
            'registration_failed': (StandardResponseMessages.REGISTRATION_FAILED, StandardResponseCodes.REGISTRATION_FAILED),
            'otp_expired': (StandardResponseMessages.OTP_EXPIRED, StandardResponseCodes.OTP_EXPIRED),
            'otp_already_used': (StandardResponseMessages.OTP_ALREADY_USED, StandardResponseCodes.OTP_ALREADY_USED),
            'otp_too_many_attempts': (StandardResponseMessages.OTP_TOO_MANY_ATTEMPTS, StandardResponseCodes.OTP_TOO_MANY_ATTEMPTS),
            'otp_invalid': (StandardResponseMessages.OTP_INVALID, StandardResponseCodes.OTP_INVALID),
            'token_invalid': (StandardResponseMessages.TOKEN_INVALID, StandardResponseCodes.TOKEN_INVALID),
            'token_required': (StandardResponseMessages.TOKEN_REQUIRED, StandardResponseCodes.TOKEN_REQUIRED),
            'token_revoked': (StandardResponseMessages.TOKEN_REVOKED, StandardResponseCodes.TOKEN_REVOKED),
            'authentication_failed': (StandardResponseMessages.AUTHENTICATION_FAILED, StandardResponseCodes.AUTHENTICATION_FAILED),
            'company_required': (StandardResponseMessages.COMPANY_REQUIRED, StandardResponseCodes.COMPANY_REQUIRED),
            'premium_required': (StandardResponseMessages.PREMIUM_REQUIRED, StandardResponseCodes.PREMIUM_REQUIRED),
            'user_found': (StandardResponseCodes.USER_FOUND, StandardResponseMessages.USER_FOUND),
            'invite_expired': (StandardResponseMessages.INVITE_EXPIRED, StandardResponseCodes.INVITE_EXPIRED),
            'invite_already_accepted': (StandardResponseMessages.INVITE_ALREADY_ACCEPTED, StandardResponseCodes.INVITE_ALREADY_ACCEPTED),
            'invite_not_found': (StandardResponseMessages.INVITE_NOT_FOUND, StandardResponseCodes.INVITE_NOT_FOUND),
            'invite_already_pending': (StandardResponseMessages.INVITE_ALREADY_PENDING, StandardResponseCodes.INVITE_ALREADY_PENDING),
            'fetch_invite_failed': (StandardResponseMessages.FETCH_INVITE_FAILED, StandardResponseCodes.FETCH_INVITE_FAILED),
            "analytics_computation_failed": (StandardResponseMessages.ANALYTICS_COMPUTATION_FAILED, StandardResponseCodes.ANALYTICS_COMPUTATION_FAILED),
        }
        message, code = type_mapping.get(response_type, (StandardResponseMessages.ERROR_GENERIC, StandardResponseCodes.ERROR_GENERIC))
        return ServiceResponse(success=False, message=message, code=code, errors=errors)
    
    @staticmethod
    def custom_response(success: bool, message: str, code: str, data=None, errors=None):
        """Custom response when standard types don't fit exactly"""
        return ServiceResponse(
            success=success,
            message=message,
            code=code,
            data=data,
            errors=errors
        )
