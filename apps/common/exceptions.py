from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from .response_builder import ResponseBuilder


def custom_exception_handler(exc, context):
    """Custom exception handler to format JWT errors according to API standard"""
    
    # Handle JWT authentication errors
    if isinstance(exc, (InvalidToken, TokenError)):
        error_message = str(exc)
        
        # Determine the specific error type
        if "token_not_valid" in error_message.lower():
            return ResponseBuilder.error('token_invalid', {
                'message': 'Authentication token is invalid or expired'
            }).to_response(status_code=status.HTTP_401_UNAUTHORIZED)
        elif "token_not_found" in error_message.lower():
            return ResponseBuilder.error('token_required', {
                'message': 'Authentication token required'
            }).to_response(status_code=status.HTTP_401_UNAUTHORIZED)
        elif "token_blacklisted" in error_message.lower():
            return ResponseBuilder.error('token_revoked', {
                'message': 'Authentication token has been revoked'
            }).to_response(status_code=status.HTTP_401_UNAUTHORIZED)
        else:
            return ResponseBuilder.error('authentication_failed', {
                'message': 'Authentication failed'
            }).to_response(status_code=status.HTTP_401_UNAUTHORIZED)
    
    # Handle other authentication errors
    if hasattr(exc, 'detail') and isinstance(exc.detail, dict):
        if 'detail' in exc.detail and 'token' in exc.detail['detail'].lower():
            return ResponseBuilder.error('token_required', {
                'message': 'Authentication token required'
            }).to_response(status_code=status.HTTP_401_UNAUTHORIZED)
    
    # Call the default exception handler for other exceptions
    response = exception_handler(exc, context)
    
    if response is not None:
        # Format other exceptions to match API standard
        if isinstance(response.data, dict):
            return ResponseBuilder.error('validation', response.data).to_response()
        else:
            return ResponseBuilder.error('server_error', {
                'message': str(response.data) if response.data else 'An error occurred'
            }).to_response()
    
    return response 