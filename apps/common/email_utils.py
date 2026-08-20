import random
import string
from django.contrib.auth.tokens import default_token_generator
from .email_service import send_custom_email
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.conf import settings
from apps.users.models import PasswordResetOTP
from decouple import config
from django.utils.encoding import force_str
import logging
logger = logging.getLogger(__name__)

# Global logo URL variable
logo_url = None

def get_logo_url():
    """Get the full URL for the logo image based on environment settings"""
    global logo_url
    logo_url = f"{settings.BASE_URL}{settings.STATIC_URL}images/logo.jpg"
    return logo_url

def send_invitation_email(email, temp_password, company_name):
    subject = f"You're Invited to Join {company_name} on Propulse"
    
    # Get the logo URL (sets global logo_url variable)
    get_logo_url()
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Invitation to Join {company_name} on Propulse</title>
    </head>
    <body style="margin: 0; padding: 0; background-color: #f8fafc; font-family: Arial, sans-serif;">
        <div style="max-width: 600px; margin: 0 auto; background-color: #ffffff; box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);">
            <!-- Header with Logo -->
            <div style="background: linear-gradient(135deg, #6B46C1 0%, #8B5CF6 100%); padding: 40px 30px; text-align: center;">
                <!-- ProPulse Logo -->
                <div style="display: inline-block; margin-bottom: 20px;">
                    <img src="{logo_url}" alt="ProPulse" style="height: 60px; width: auto;">
                </div>
                
                <h1 style="color: #ffffff; margin: 0; font-size: 28px; font-weight: 300;">You're Invited!</h1>
            </div>
            
            <!-- Main Content -->
            <div style="padding: 40px 30px;">
                <h2 style="color: #1f2937; margin-bottom: 20px; font-size: 24px;">Welcome to {company_name}!</h2>
                
                <p style="color: #4b5563; line-height: 1.6; margin-bottom: 20px; font-size: 16px;">
                    Hello! You have been invited to join <strong style="color: #6B46C1;">{company_name}</strong> on ProPulse.
                </p>
                
                <div style="background-color: #f3f4f6; border-left: 4px solid #6B46C1; padding: 20px; margin: 25px 0; border-radius: 0 8px 8px 0;">
                    <h3 style="color: #1f2937; margin-top: 0; margin-bottom: 15px; font-size: 18px;">Your Login Credentials:</h3>
                    <p style="color: #4b5563; margin: 0; line-height: 1.6;">
                        <strong>Email:</strong> {email}<br>
                        <strong>Temporary Password:</strong> <span style="background-color: #6B46C1; color: #ffffff; padding: 8px 12px; border-radius: 6px; font-family: monospace; font-size: 14px;">{temp_password}</span>
                    </p>
                </div>
                
                <div style="background: linear-gradient(135deg, #6B46C1 0%, #8B5CF6 100%); padding: 25px; border-radius: 12px; text-align: center; margin: 30px 0;">
                    <h3 style="color: #ffffff; margin: 0 0 15px 0; font-size: 20px;">Important Next Steps</h3>
                    <p style="color: #e0e7ff; margin: 0; line-height: 1.5;">
                        Please log in and change your password after your first login for security.
                    </p>
                </div>
                
                <p style="color: #4b5563; line-height: 1.6; margin-bottom: 0; font-size: 16px;">
                    We're excited to have you on board!
                </p>
            </div>
            
            <!-- Footer -->
            <div style="background-color: #f8fafc; padding: 30px; text-align: center; border-top: 1px solid #e5e7eb;">
                <p style="color: #6b7280; margin: 0 0 15px 0; font-size: 14px;">
                    <strong>Best regards,</strong><br>
                    The ProPulse Team
                </p>
                
                <div style="margin-top: 20px;">
                    <div style="display: inline-block; margin: 0 10px;">
                        <img src="{logo_url}" alt="ProPulse" style="height: 40px; width: auto;">
                        <span style="font-size: 12px; color: #6B46C1; font-weight: 600; display: block; margin-top: 5px;">ProPulse</span>
                    </div>
                </div>
            </div>
        </div>
    </body>
    </html>
    """
    
    text_content = f"""Hello!

You have been invited to join {company_name} on Propulse.

Your login credentials:
Email: {email}
Temporary Password: {temp_password}

Please log in and change your password after your first login for security.

We're excited to have you on board!

Best regards,
The ProPulse Team"""

    return send_custom_email(
        to_email=email,
        to_name="User",
        subject=subject,
        html_content=html_content,
        text_content=text_content
    )



def send_client_invitation_email(email, name, project_name, project_code, company_name):
    subject = f"You're Invited to View Your Project with {company_name}"

    # Get the logo URL (sets global logo_url variable)
    get_logo_url()
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Project Invitation - {project_name}</title>
    </head>
    <body style="margin: 0; padding: 0; background-color: #f8fafc; font-family: Arial, sans-serif;">
        <div style="max-width: 600px; margin: 0 auto; background-color: #ffffff; box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);">
            <!-- Header with Logo -->
            <div style="background: linear-gradient(135deg, #6B46C1 0%, #8B5CF6 100%); padding: 40px 30px; text-align: center;">
                <!-- ProPulse Logo -->
                <div style="display: inline-block; margin-bottom: 20px;">
                    <img src="{logo_url}" alt="ProPulse" style="height: 60px; width: auto;">
                </div>
                
                <h1 style="color: #ffffff; margin: 0; font-size: 28px; font-weight: 300;">Project Invitation</h1>
            </div>
            
            <!-- Main Content -->
            <div style="padding: 40px 30px;">
                <h2 style="color: #1f2937; margin-bottom: 20px; font-size: 24px;">Hi {name},</h2>
                
                <p style="color: #4b5563; line-height: 1.6; margin-bottom: 20px; font-size: 16px;">
                    <strong style="color: #6B46C1;">{company_name}</strong> has just created a project for you titled <strong>{project_name}</strong>.
                </p>
                
                <div style="background-color: #f3f4f6; border-left: 4px solid #6B46C1; padding: 20px; margin: 25px 0; border-radius: 0 8px 8px 0;">
                    <h3 style="color: #1f2937; margin-top: 0; margin-bottom: 15px; font-size: 18px;">Your Project Access:</h3>
                    <p style="color: #4b5563; margin: 0; line-height: 1.6;">
                        <strong>Project Name:</strong> {project_name}<br>
                        <strong>Access Code:</strong> <span style="background-color: #6B46C1; color: #ffffff; padding: 8px 12px; border-radius: 6px; font-family: monospace; font-size: 14px;">{project_code}</span>
                    </p>
                </div>
                
                <div style="background: linear-gradient(135deg, #6B46C1 0%, #8B5CF6 100%); padding: 25px; border-radius: 12px; text-align: center; margin: 30px 0;">
                    <h3 style="color: #ffffff; margin: 0 0 15px 0; font-size: 20px;">How to Access Your Project</h3>
                    <p style="color: #e0e7ff; margin: 0; line-height: 1.5;">
                        Use your registered email and this access code to log in and view your project dashboard.
                    </p>
                </div>
                
                <p style="color: #4b5563; line-height: 1.6; margin-bottom: 0; font-size: 16px;">
                    Welcome to ProPulse! We're excited to help you stay updated on your project progress.
                </p>
            </div>
            
            <!-- Footer -->
            <div style="background-color: #f8fafc; padding: 30px; text-align: center; border-top: 1px solid #e5e7eb;">
                <p style="color: #6b7280; margin: 0 0 15px 0; font-size: 14px;">
                    <strong>Best regards,</strong><br>
                    The ProPulse Team
                </p>
                
                <div style="margin-top: 20px;">
                    <div style="display: inline-block; margin: 0 10px;">
                        <img src="{logo_url}" alt="ProPulse" style="height: 40px; width: auto;">
                        <span style="font-size: 12px; color: #6B46C1; font-weight: 600; display: block; margin-top: 5px;">ProPulse</span>
                    </div>
                </div>
            </div>
            
            <div class="footer">
                <p>This notification was sent by <strong>ProPulse</strong>. You're receiving this because you're a client on the <strong>{project_name}</strong> project.</p>
                <p>ProPulse helps teams stay organized and track projects in real time.</p>
            </div>
        </div>
    </body>
    </html>
    """
    text_content = f"""Hi {name},

{company_name} has just created a project for you titled {project_name}.

Your project access:
Project Name: {project_name}
Access Code: {project_code}

Use your registered email and this access code to log in and view your project dashboard.

Welcome to ProPulse! We're excited to help you stay updated on your project progress.

Best regards,
The ProPulse Team"""
    return send_custom_email(
        to_email=email,
        to_name=name,
        subject=subject,
        html_content=html_content,
        text_content=text_content
    )

def send_verification_email(user, otp_code, request):
    """Send email verification OTP to user"""
    try:
        # Get the logo URL (sets global logo_url variable)
        get_logo_url()
        
        # Email content
        html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Email Verification - ProPulse</title>
    </head>
    <body style="margin: 0; padding: 0; background-color: #f8fafc; font-family: Arial, sans-serif;">
        <div style="max-width: 600px; margin: 0 auto; background-color: #ffffff; box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);">
            <!-- Header with Logo -->
            <div style="background: linear-gradient(135deg, #6B46C1 0%, #8B5CF6 100%); padding: 40px 30px; text-align: center;">
                <!-- ProPulse Logo -->
                <div style="display: inline-block; margin-bottom: 20px;">
                    <img src="{logo_url}" alt="ProPulse" style="height: 60px; width: auto;">
                </div>
                
                <h1 style="color: #ffffff; margin: 0; font-size: 28px; font-weight: 300;">Email Verification</h1>
            </div>
            
            <!-- Main Content -->
            <div style="padding: 40px 30px;">
                <h2 style="color: #1f2937; margin-bottom: 20px; font-size: 24px;">Hi {user.first_name},</h2>
                
                <p style="color: #4b5563; line-height: 1.6; margin-bottom: 20px; font-size: 16px;">
                    Please verify your email address using the verification code below:
                </p>
                
                <div style="background: linear-gradient(135deg, #6B46C1 0%, #8B5CF6 100%); padding: 30px; border-radius: 12px; text-align: center; margin: 30px 0;">
                    <h1 style="color: #ffffff; font-size: 36px; font-weight: bold; margin: 0; letter-spacing: 8px; font-family: monospace;">
                        {otp_code}
                    </h1>
                </div>
                
                <div style="background-color: #fef3c7; border-left: 4px solid #f59e0b; padding: 20px; margin: 25px 0; border-radius: 0 8px 8px 0;">
                    <p style="color: #92400e; margin: 0; line-height: 1.6;">
                        <strong>⏰ This code will expire in 10 minutes.</strong>
                    </p>
                </div>
                
                <p style="color: #4b5563; line-height: 1.6; margin-bottom: 20px; font-size: 16px;">
                    Enter this code in the app to verify your email address.
                </p>
                
                <p style="color: #4b5563; line-height: 1.6; margin-bottom: 0; font-size: 16px;">
                    If you didn't create this account, please ignore this email.
                </p>
            </div>
            
            <!-- Footer -->
            <div style="background-color: #f8fafc; padding: 30px; text-align: center; border-top: 1px solid #e5e7eb;">
                <p style="color: #6b7280; margin: 0 0 15px 0; font-size: 14px;">
                    <strong>Best regards,</strong><br>
                    The ProPulse Team
                </p>
                
                <div style="margin-top: 20px;">
                    <div style="display: inline-block; margin: 0 10px;">
                        <img src="{logo_url}" alt="ProPulse" style="height: 40px; width: auto;">
                        <span style="font-size: 12px; color: #6B46C1; font-weight: 600; display: block; margin-top: 5px;">ProPulse</span>
                    </div>
                </div>
            </div>
        </div>
    </body>
    </html>
    """
        
        text_content = f"""
Hi {user.first_name},

Please verify your email address using this verification code:

{otp_code}

This code will expire in 10 minutes.

Enter this code in the app to verify your email address.

If you didn't create this account, please ignore this email.

Best regards,
The ProPulse Team
        """.strip()
                
        # Send the email
        result = send_custom_email(
            to_email=user.email,
            to_name=f"{user.first_name} {user.last_name}",
            subject="Email Verification Code - Propulse",
            html_content=html_content,
            text_content=text_content
        )

        # Console logging
        print("\n" + "="*50)
        print("EMAIL VERIFICATION OTP DEBUG")
        print("="*50)
        print(f"To: {user.email}")
        print(f"OTP Code: {otp_code}")
        print(f"Result: {result}")
        print("="*50 + "\n")
        
        logger.info(f"Verification OTP sent to {user.email}: {result}")
        
        return result
        
    except Exception as e:
        logger.error(f"Failed to send verification OTP: {str(e)}")
        print(f"Failed to send verification OTP: {str(e)}")
        return False


def send_password_reset_otp(user, request):
    """Send password reset OTP"""
    try:
        # Generate OTP (expires in 5 minutes)
        from apps.users.models import PasswordResetOTP
        otp = PasswordResetOTP.generate_otp(user, expiration_minutes=5)
        
        # Email content
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Password Reset - ProPulse</title>
        </head>
        <body style="margin: 0; padding: 0; background-color: #f8fafc; font-family: Arial, sans-serif;">
            <div style="max-width: 600px; margin: 0 auto; background-color: #ffffff; box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);">
                <!-- Header with Logo -->
                <div style="background: linear-gradient(135deg, #6B46C1 0%, #8B5CF6 100%); padding: 40px 30px; text-align: center;">
                    <!-- ProPulse Logo -->
                    <div style="display: inline-block; margin-bottom: 20px;">
                        <img src="{logo_url}" alt="ProPulse" style="height: 60px; width: auto;">
                    </div>
                    
                    <h1 style="color: #ffffff; margin: 0; font-size: 28px; font-weight: 300;">Password Reset</h1>
                </div>
                
                <!-- Main Content -->
                <div style="padding: 40px 30px;">
                    <h2 style="color: #1f2937; margin-bottom: 20px; font-size: 24px;">Hi {user.first_name},</h2>
                    
                    <p style="color: #4b5563; line-height: 1.6; margin-bottom: 20px; font-size: 16px;">
                        Your password reset code is:
                    </p>
                    
                    <div style="background: linear-gradient(135deg, #6B46C1 0%, #8B5CF6 100%); padding: 30px; border-radius: 12px; text-align: center; margin: 30px 0;">
                        <h1 style="color: #ffffff; font-size: 36px; font-weight: bold; margin: 0; letter-spacing: 8px; font-family: monospace;">
                            {otp.code}
                        </h1>
                    </div>
                    
                    <div style="background-color: #fef3c7; border-left: 4px solid #f59e0b; padding: 20px; margin: 25px 0; border-radius: 0 8px 8px 0;">
                        <p style="color: #92400e; margin: 0; line-height: 1.6;">
                            <strong>⏰ This code will expire in 1 minute.</strong>
                        </p>
                    </div>
                    
                    <p style="color: #4b5563; line-height: 1.6; margin-bottom: 20px; font-size: 16px;">
                        Enter this code along with your new password to reset your account password.
                    </p>
                    
                    <p style="color: #4b5563; line-height: 1.6; margin-bottom: 0; font-size: 16px;">
                        If you didn't request this password reset, please ignore this email.
                    </p>
                </div>
                
                <!-- Footer -->
                <div style="background-color: #f8fafc; padding: 30px; text-align: center; border-top: 1px solid #e5e7eb;">
                    <p style="color: #6b7280; margin: 0 0 15px 0; font-size: 14px;">
                        <strong>Best regards,</strong><br>
                        The ProPulse Team
                    </p>
                    
                    <div style="margin-top: 20px;">
                        <div style="display: inline-block; margin: 0 10px;">
                            <img src="{logo_url}" alt="ProPulse" style="height: 40px; width: auto;">
                            <span style="font-size: 12px; color: #6B46C1; font-weight: 600; display: block; margin-top: 5px;">ProPulse</span>
                        </div>
                    </div>
                </div>
            </div>
        </body>
        </html>
        """
        
        text_content = f"""
Hi {user.first_name},

Your password reset code is:

{otp.code}

This code will expire in 1 minute.

Enter this code along with your new password to reset your account password.

If you didn't request this password reset, please ignore this email.

Best regards,
The ProPulse Team
        
        """.strip()
        
        # Send the email
        result = send_custom_email(
            to_email=user.email,
            to_name=f"{user.first_name} {user.last_name}",
            subject="Password Reset Code - Propulse",
            html_content=html_content,
            text_content=text_content
        )
        
        # Console logging
        print("\n" + "="*50)
        print("PASSWORD RESET OTP DEBUG")
        print("="*50)
        print(f"To: {user.email}")
        print(f"OTP Code: {otp.code}")
        print(f"Result: {result}")
        print("="*50 + "\n")
        
        logger.info(f"Password reset OTP sent to {user.email}: {result}")
        
        return result
        
    except Exception as e:
        logger.error(f"Failed to send password reset OTP: {str(e)}")
        print(f"Failed to send password reset OTP: {str(e)}")
        return False

def send_2fa_code_email(email, name, code):
    subject = "Your 2FA Code - Propulse"

    # Get the logo URL (sets global logo_url variable)
    get_logo_url()
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>2FA Code - ProPulse</title>
    </head>
    <body style="margin: 0; padding: 0; background-color: #f8fafc; font-family: Arial, sans-serif;">
        <div style="max-width: 600px; margin: 0 auto; background-color: #ffffff; box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);">
            <!-- Header with Logo -->
            <div style="background: linear-gradient(135deg, #6B46C1 0%, #8B5CF6 100%); padding: 40px 30px; text-align: center;">
                <!-- ProPulse Logo -->
                <div style="display: inline-block; margin-bottom: 20px;">
                    <img src="{logo_url}" alt="ProPulse" style="height: 60px; width: auto;">
                </div>
                
                <h1 style="color: #ffffff; margin: 0; font-size: 28px; font-weight: 300;">2FA Authentication</h1>
            </div>
            
            <!-- Main Content -->
            <div style="padding: 40px 30px;">
                <h2 style="color: #1f2937; margin-bottom: 20px; font-size: 24px;">Hi {name},</h2>
                
                <p style="color: #4b5563; line-height: 1.6; margin-bottom: 20px; font-size: 16px;">
                    Your 2FA code is:
                </p>
                
                <div style="background: linear-gradient(135deg, #6B46C1 0%, #8B5CF6 100%); padding: 30px; border-radius: 12px; text-align: center; margin: 30px 0;">
                    <h1 style="color: #ffffff; font-size: 36px; font-weight: bold; margin: 0; letter-spacing: 8px; font-family: monospace;">
                        {code}
                    </h1>
                </div>
                
                <div style="background-color: #fef3c7; border-left: 4px solid #f59e0b; padding: 20px; margin: 25px 0; border-radius: 0 8px 8px 0;">
                    <p style="color: #92400e; margin: 0; line-height: 1.6;">
                        <strong>⏰ This code will expire in 10 minutes.</strong>
                    </p>
                </div>
                
                <p style="color: #4b5563; line-height: 1.6; margin-bottom: 0; font-size: 16px;">
                    If you didn't request this, please ignore this email.
                </p>
            </div>
            
            <!-- Footer -->
            <div style="background-color: #f8fafc; padding: 30px; text-align: center; border-top: 1px solid #e5e7eb;">
                <p style="color: #6b7280; margin: 0 0 15px 0; font-size: 14px;">
                    <strong>Best regards,</strong><br>
                    The ProPulse Team
                </p>
                
                <div style="margin-top: 20px;">
                    <div style="display: inline-block; margin: 0 10px;">
                        <img src="{logo_url}" alt="ProPulse" style="height: 40px; width: auto;">
                        <span style="font-size: 12px; color: #6B46C1; font-weight: 600; display: block; margin-top: 5px;">ProPulse</span>
                    </div>
                </div>
            </div>
        </div>
    </body>
    </html>
    """
    text_content = f"""Hi {name},

Your 2FA code is:

{code}

This code will expire in 10 minutes.

If you didn't request this, please ignore this email.

Best regards,
The ProPulse Team"""
    return send_custom_email(
        to_email=email,
        to_name=name,
        subject=subject,
        html_content=html_content,
        text_content=text_content
    ) 

def generate_backup_codes():
    """Generate backup codes for 2FA"""
    codes = []
    for _ in range(10):
        code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
        codes.append(code)
    return codes

def generate_device_id():
    """Generate a unique device ID"""
    return ''.join(random.choices(string.ascii_lowercase + string.digits, k=32))

def format_phone_number(phone):
    """Format phone number for display"""
    if not phone:
        return ""
    
    # Remove all non-digit characters
    digits = ''.join(filter(str.isdigit, phone))
    
    # Format based on length
    if len(digits) == 10:
        return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
    elif len(digits) == 11 and digits[0] == '1':
        return f"+1 ({digits[1:4]}) {digits[4:7]}-{digits[7:]}"
    else:
        return phone


def send_waitlist_confirmation_email(email, name):
    """Send waitlist confirmation email"""
    subject = "Welcome to ProPulse Waitlist!"
    
    # Get the logo URL (sets global logo_url variable)
    get_logo_url()
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Welcome to ProPulse Waitlist</title>
    </head>
    <body style="margin: 0; padding: 0; background-color: #f8fafc; font-family: Arial, sans-serif;">
        <div style="max-width: 600px; margin: 0 auto; background-color: #ffffff; box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);">
            <!-- Header with Logo -->
            <div style="background: linear-gradient(135deg, #6B46C1 0%, #8B5CF6 100%); padding: 40px 30px; text-align: center;">
                <!-- ProPulse Logo -->
                <div style="display: inline-block; margin-bottom: 20px;">
                    <img src="{logo_url}" alt="ProPulse" style="height: 60px; width: auto;">
                </div>
                
                <h1 style="color: #ffffff; margin: 0; font-size: 28px; font-weight: 300;">Welcome to the Waitlist!</h1>
            </div>
            
            <!-- Main Content -->
            <div style="padding: 40px 30px;">
                <h2 style="color: #1f2937; margin-bottom: 20px; font-size: 24px;">Hello {name},</h2>
                
                <p style="color: #4b5563; line-height: 1.6; margin-bottom: 20px; font-size: 16px;">
                    Thank you for your interest in <strong style="color: #6B46C1;">ProPulse</strong>. We are pleased to confirm that you have successfully joined our exclusive waiting list.
                </p>
                
                <p style="color: #4b5563; line-height: 1.6; margin-bottom: 20px; font-size: 16px;">
                    As a valued early subscriber, you will receive priority notification once access becomes available. In the meantime, we will keep you informed of product updates, release timelines, and any exclusive opportunities to preview our platform.
                </p>
                
                <div style="background-color: #f3f4f6; border-left: 4px solid #6B46C1; padding: 20px; margin: 25px 0; border-radius: 0 8px 8px 0;">
                    <h3 style="color: #1f2937; margin-top: 0; margin-bottom: 15px; font-size: 18px;">What to expect next:</h3>
                    <ul style="color: #4b5563; line-height: 1.6; margin: 0; padding-left: 20px;">
                        <li style="margin-bottom: 8px;">🚀 <strong>Early notification</strong> when access is granted</li>
                        <li style="margin-bottom: 8px;">📢 <strong>Product updates</strong> and feature announcements</li>
                        <li style="color: #4b5563; line-height: 1.6; margin-bottom: 8px;">💡 <strong>Exclusive opportunities</strong> to provide feedback before public release</li>
                        <li style="margin-bottom: 0;">🎯 <strong>Priority access</strong> to our beta testing program</li>
                    </ul>
                </div>
                
                <p style="color: #4b5563; line-height: 1.6; margin-bottom: 20px; font-size: 16px;">
                    We appreciate your patience and enthusiasm as we finalize <strong style="color: #6B46C1;">ProPulse</strong>. Our team is committed to delivering a solution that helps you track the progress of your projects, make real-time client updates seamless, and improve team collaboration.
                </p>
                
                <div style="background: linear-gradient(135deg, #6B46C1 0%, #8B5CF6 100%); padding: 25px; border-radius: 12px; text-align: center; margin: 30px 0;">
                    <h3 style="color: #ffffff; margin: 0 0 15px 0; font-size: 20px;">Stay Connected</h3>
                    <p style="color: #e0e7ff; margin: 0; line-height: 1.5;">
                        We'll keep you updated on our progress and notify you as soon as you can get your hands on ProPulse!
                    </p>
                </div>
                
                <p style="color: #4b5563; line-height: 1.6; margin-bottom: 20px; font-size: 16px;">
                    Should you have any questions, please don't hesitate to reach out at 
                    <a href="mailto:support@Jilconsoftwaresolutions.com" style="color: #6B46C1; text-decoration: none; font-weight: 600;">support@Jilconsoftwaresolutions.com</a>
                </p>
                
                <p style="color: #4b5563; line-height: 1.6; margin-bottom: 0; font-size: 16px;">
                    Thank you again for joining us on this exciting journey.
                </p>
            </div>
            
            <!-- Footer -->
            <div style="background-color: #f8fafc; padding: 30px; text-align: center; border-top: 1px solid #e5e7eb;">
                <p style="color: #6b7280; margin: 0 0 15px 0; font-size: 14px;">
                    <strong>Best regards,</strong><br>
                    Williams Henry<br>
                    Co-Founder<br>
                    Jilcon Software Solutions Limited
                </p>
                
                <div style="margin-top: 20px;">
                    <div style="display: inline-block; margin: 0 10px;">
                        <img src="{logo_url}" alt="ProPulse" style="height: 40px; width: auto;">
                        <span style="font-size: 12px; color: #6B46C1; font-weight: 600; display: block; margin-top: 5px;">ProPulse</span>
                    </div>
                </div>
            </div>
        </div>
    </body>
    </html>
    """
    
    text_content = f"""Hello {name},

Thank you for your interest in ProPulse. We are pleased to confirm that you have successfully joined our exclusive waiting list.

As a valued early subscriber, you will receive priority notification once access becomes available. In the meantime, we will keep you informed of product updates, release timelines, and any exclusive opportunities to preview our platform.

What to expect next:
🚀 Early notification when access is granted
📢 Product updates and feature announcements
💡 Exclusive opportunities to provide feedback before public release
🎯 Priority access to our beta testing program

We appreciate your patience and enthusiasm as we finalize ProPulse. Our team is committed to delivering a solution that helps you track the progress of your projects, make real-time client updates seamless, and improve team collaboration.

We'll keep you updated on our progress and notify you as soon as you can get your hands on ProPulse!

Should you have any questions, please don't hesitate to reach out at support@Jilconsoftwaresolutions.com.

Thank you again for joining us on this exciting journey.

Best regards,
Williams Henry,
Co-Founder,
Jilcon Software Solutions Limited."""

    return send_custom_email(
        to_email=email,
        to_name=name,
        subject=subject,
        html_content=html_content,
        text_content=text_content
    ) 

def send_account_activation_confirmation_email(user):
    """Send account activation confirmation email after successful email verification"""
    subject = "Welcome to ProPulse - Your Account is Now Active!"
    
    # Get the logo URL (sets global logo_url variable)
    get_logo_url()
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Account Activated - Welcome to ProPulse</title>
    </head>
    <body style="margin: 0; padding: 0; background-color: #f8fafc; font-family: Arial, sans-serif;">
        <div style="max-width: 600px; margin: 0 auto; background-color: #ffffff; box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);">
            <!-- Header with Logo -->
            <div style="background: linear-gradient(135deg, #6B46C1 0%, #8B5CF6 100%); padding: 40px 30px; text-align: center;">
                <!-- ProPulse Logo -->
                <div style="display: inline-block; margin-bottom: 20px;">
                    <img src="{logo_url}" alt="ProPulse" style="height: 60px; width: auto;">
                </div>
                
                <h1 style="color: #ffffff; margin: 0; font-size: 28px; font-weight: 300;">Account Activated!</h1>
            </div>
            
            <!-- Main Content -->
            <div style="padding: 40px 30px;">
                <h2 style="color: #1f2937; margin-bottom: 20px; font-size: 24px;">Hello {user.first_name},</h2>
                
                <p style="color: #4b5563; line-height: 1.6; margin-bottom: 20px; font-size: 16px;">
                    Congratulations! Your email has been successfully verified and your <strong style="color: #6B46C1;">ProPulse</strong> account is now fully activated.
                </p>
                
                <div style="background: linear-gradient(135deg, #10B981 0%, #34D399 100%); padding: 25px; border-radius: 12px; text-align: center; margin: 30px 0;">
                    <h3 style="color: #ffffff; margin: 0 0 15px 0; font-size: 20px;">Account Successfully Activated</h3>
                    <p style="color: #d1fae5; margin: 0; line-height: 1.5;">
                        You can now access all features of your ProPulse account
                    </p>
                </div>
                
                <div style="background-color: #f3f4f6; border-left: 4px solid #6B46C1; padding: 20px; margin: 25px 0; border-radius: 0 8px 8px 0;">
                    <h3 style="color: #1f2937; margin-top: 0; margin-bottom: 15px; font-size: 18px;">What you can do now:</h3>
                    <ul style="color: #4b5563; line-height: 1.6; margin: 0; padding-left: 20px;">
                        <li style="margin-bottom: 8px;"><strong>Complete your company setup</strong> to get started</li>
                        <li style="margin-bottom: 8px;"><strong>Create your first project</strong> and start tracking progress</li>
                        <li style="margin-bottom: 8px;"><strong>Invite team members</strong> to collaborate on projects</li>
                        <li style="margin-bottom: 8px;"><strong>Invite clients</strong> to view project updates</li>
                        <li style="margin-bottom: 0;"><strong>Use real-time chat</strong> to communicate with your team</li>
                    </ul>
                </div>
                
                <p style="color: #4b5563; line-height: 1.6; margin-bottom: 20px; font-size: 16px;">
                    Need help getting started? Our support team is here to assist you at 
                    <a href="mailto:support@Jilconsoftwaresolutions.com" style="color: #6B46C1; text-decoration: none; font-weight: 600;">support@Jilconsoftwaresolutions.com</a>
                </p>
                
                <div style="background: linear-gradient(135deg, #6B46C1 0%, #8B5CF6 100%); padding: 25px; border-radius: 12px; text-align: center; margin: 30px 0;">
                    <h3 style="color: #ffffff; margin: 0 0 15px 0; font-size: 20px;">Ready to Get Started?</h3>
                    <p style="color: #e0e7ff; margin: 0; line-height: 1.5;">
                        Log in to your account and start managing your projects like a pro!
                    </p>
                </div>
                
                <p style="color: #4b5563; line-height: 1.6; margin-bottom: 0; font-size: 16px;">
                    Welcome to the ProPulse family! We're excited to help you streamline your project management.
                </p>
            </div>
            
            <!-- Footer -->
            <div style="background-color: #f8fafc; padding: 30px; text-align: center; border-top: 1px solid #e5e7eb;">
                <p style="color: #6b7280; margin: 0 0 15px 0; font-size: 14px;">
                    <strong>Best regards,</strong><br>
                    The ProPulse Team<br>
                    Jilcon Software Solutions Limited
                </p>
                
                <div style="margin-top: 20px;">
                    <div style="display: inline-block; margin: 0 10px;">
                        <img src="{logo_url}" alt="ProPulse" style="height: 40px; width: auto;">
                        <span style="font-size: 12px; color: #6B46C1; font-weight: 600; display: block; margin-top: 5px;">ProPulse</span>
                    </div>
                </div>
            </div>
        </div>
    </body>
    </html>
    """
    
    text_content = f"""Hello {user.first_name},

Congratulations! Your email has been successfully verified and your ProPulse account is now fully activated.

Account Successfully Activated
You can now access all features of your ProPulse account.

What you can do now:
- Complete your company setup to get started
- Create your first project and start tracking progress
- Invite team members to collaborate on projects
- Invite clients to view project updates
- Use real-time chat to communicate with your team

Need help getting started? Our support team is here to assist you at support@Jilconsoftwaresolutions.com.

Welcome to the ProPulse family! We're excited to help you streamline your project management.

Best regards,
The ProPulse Team
Jilcon Software Solutions Limited"""

    return send_custom_email(
        to_email=user.email,
        to_name=user.get_full_name(),
        subject=subject,
        html_content=html_content,
        text_content=text_content
    )


def send_team_invite_email(email, inviter_name, project_name, company_name, accept_url, user_exists=False, role="team_member", download_link="https://getpropulse.app"):
    """Send team invitation email with professional design"""
    global logo_url
    
    # Set subject based on role
    if role == "client":
        subject = f"You're Invited to View Your Project with {company_name}"
    else:
        subject = f"You're invited to join {company_name} on ProPulse"
    
    # Professional lilac color scheme (ProPulse brand)
    lilac_primary = "#6B46C1"
    lilac_light = "#8B5CF6"
    text_dark = "#1F2937"
    text_light = "#6B7280"
    border_color = "#E5E7EB"
    
    # Get the logo URL (sets global logo_url variable)
    logo_url = get_logo_url()
    
    # Generate content based on role
    if role == "client":
        # Client-specific content
        header_title = f"You're Invited to View Your Project with {company_name}"
        invitation_text = f"{company_name} has just created a project for you titled <strong>{project_name}</strong>.<br><br>You can track your project's progress in real time, receive timely updates, and even leave comments—right from our secure platform."
        
        # Client access instructions 
        access_instructions = f"""
        <div style="background-color: #f3f4f6; border-left: 4px solid #6B46C1; padding: 20px; margin: 25px 0; border-radius: 0 8px 8px 0;">
            <h3 style="color: #1f2937; margin-top: 0; margin-bottom: 15px; font-size: 18px;">To get started:</h3>
            <ol style="color: #4b5563; margin: 0; padding-left: 20px; line-height: 1.6;">
                <li style="margin-bottom: 8px;">Download the app here: <a href="{download_link}" style="color: #6B46C1; text-decoration: none; font-weight: 600;">{download_link}</a></li>
                <li style="margin-bottom: 0;">Use your registered email: <strong>{email}</strong></li>
            </ol>
        </div>
        """
        
        cta_button_text = "View Your Project"
        closing_text = "Let us know if you need help getting started.<br><br>Warm regards,<br>The ProPulse Team"
        
    else:
        # Team member content (existing)
        header_title = f"{inviter_name} has invited you to join {company_name} on <span style=\"text-decoration: underline;\">ProPulse</span>."
        invitation_text = "Accept your invitation to start collaborating on projects and tracking milestones with your team."
        access_instructions = ""
        cta_button_text = f"Join {company_name} on ProPulse"
        closing_text = """<div class="expiry-notice">
                    <strong>⚠️ This invitation will expire in 7 days. Accept now to secure your spot on the team.</strong>
                </div>
                
                <div class="post-acceptance">
                    *Once you accept, you'll be redirected to the project dashboard and can begin collaborating immediately.
                </div>
                
                <div class="ignore-section">
                    <strong>Not expecting this invitation?</strong><br>
                    If this email wasn't meant for you, you can safely <span style="text-decoration: underline;">ignore it</span>.
                </div>"""
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Team Invitation - ProPulse</title>
        <style>
            body {{
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
                line-height: 1.6;
                color: {text_dark};
                background-color: #f8fafc;
                margin: 0;
                padding: 0;
            }}
            .container {{
                max-width: 600px;
                margin: 0 auto;
                background-color: #ffffff;
                box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
            }}
            .header {{
                background: linear-gradient(135deg, {lilac_primary} 0%, {lilac_light} 100%);
                padding: 40px 30px;
                text-align: center;
            }}
            .header h1 {{
                color: #ffffff;
                margin: 0;
                font-size: 24px;
                font-weight: 600;
            }}
            .content {{
                padding: 40px 30px;
            }}
            .invitation-text {{
                font-size: 16px;
                color: {text_dark};
                line-height: 1.7;
                margin-bottom: 30px;
                font-style: italic;
            }}
            .cta-button {{
                display: inline-block;
                background-color: {lilac_primary};
                color: #ffffff !important;
                text-decoration: none;
                padding: 16px 32px;
                border-radius: 8px;
                font-weight: 600;
                font-size: 16px;
                text-align: center;
                margin: 24px 0;
                box-shadow: 0 4px 12px rgba(107, 70, 193, 0.3);
                border: none;
                cursor: pointer;
            }}
            .cta-button:hover {{
                background-color: {lilac_light};
                box-shadow: 0 6px 16px rgba(107, 70, 193, 0.4);
            }}
            .expiry-notice {{
                background-color: #fef3c7;
                border-left: 4px solid #f59e0b;
                border-radius: 6px;
                padding: 16px;
                margin: 30px 0;
                font-size: 14px;
                color: #92400e;
            }}
            .footer {{
                background-color: #f8fafc;
                text-align: center;
                padding: 30px;
                border-top: 1px solid {border_color};
                color: {text_light};
                font-size: 14px;
            }}
            .footer p {{
                margin: 8px 0;
            }}
            .cta-section {{
                text-align: center;
                margin: 30px 0;
            }}
            .post-acceptance {{
                margin-top: 20px;
                font-size: 14px;
                color: {text_light};
                font-style: italic;
            }}
            .ignore-section {{
                margin-top: 30px;
                padding-top: 20px;
                border-top: 1px solid {border_color};
                font-size: 14px;
                color: {text_light};
            }}
            .ignore-section strong {{
                color: {text_dark};
            }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <div style="display: inline-block; margin-bottom: 20px;">
                    <img src="{logo_url}" alt="ProPulse" style="height: 60px; width: auto;">
                </div>
                <h1>{header_title}</h1>
            </div>
            
            <div class="content">
                <div class="invitation-text">
                    {invitation_text}
                </div>
                
                {access_instructions}
                
                <div class="cta-section">
                    <a href="{accept_url}" class="cta-button">{cta_button_text}</a>
                </div>
                
                {closing_text}
            </div>
            
            <div class="footer">
                <p>This invitation was sent by <strong>ProPulse</strong>. ProPulse helps teams stay organized and track projects in real time.</p>
            </div>
        </div>
    </body>
    </html>
    """
    
    # Generate text content based on role
    if role == "client":
        text_content = f"""Hi there,

{company_name} has just created a project for you titled {project_name}.

You can track your project's progress in real time, receive timely updates, and even leave comments—right from our secure platform.

To get started:
1. Download the app here: {download_link}
2. Use your registered email: {email}

Let us know if you need help getting started.

Warm regards,
The ProPulse Team"""
    else:
        text_content = f"""{inviter_name} has invited you to join {company_name} on ProPulse.

Accept your invitation to start collaborating on projects and tracking milestones with your team.

JOIN {company_name.upper()} ON PROPULSE:
{accept_url}

⚠️ This invitation will expire in 7 days. Accept now to secure your spot on the team.

*Once you accept, you'll be redirected to the project dashboard and can begin collaborating immediately.

Not expecting this invitation?
If this email wasn't meant for you, you can safely ignore it.

This invitation was sent by ProPulse. ProPulse helps teams stay organized and track projects in real time."""
    
    return send_custom_email(email, email.split('@')[0], subject, html_content, text_content)


def send_invite_reminder_email(email, inviter_email, project_name, custom_message, accept_url):
    """
    Send a custom reminder message to an invitation recipient.
    
    Args:
        email: Recipient email address
        inviter_email: Email of the person sending the reminder
        project_name: Name of the project
        custom_message: Custom message from the inviter
        accept_url: URL to accept the invitation
    """
    subject = f"Reminder: Invitation to join {project_name}"
    
    html_content = f"""
    <html>
    <body>
        <p>Hello,</p>
        <p>This is a reminder about your invitation to join the project <strong>{project_name}</strong>.</p>
        <p><strong>Message from {inviter_email}:</strong></p>
        <p>{custom_message}</p>
        <p>You can accept the invitation by clicking the link below:</p>
        <p><a href="{accept_url}">Accept Invitation</a></p>
        <p>Best regards,<br>ProPulse Team</p>
    </body>
    </html>
    """
    
    text_content = f"""
    Hello,
    
    This is a reminder about your invitation to join the project {project_name}.
    
    Message from {inviter_email}:
    {custom_message}
    
    You can accept the invitation by visiting:
    {accept_url}
    
    Best regards,
    ProPulse Team
    """
    
    return send_custom_email(email, email.split('@')[0], subject, html_content, text_content)
    

def send_client_project_update_notification_email(client_email, client_name, project_name, update_type, update_details, company_name, updater_name, request=None):
    """Send project update notification email to registered client team members"""
    
    # Get the logo URL
    get_logo_url()
    
    # Generate project access URL using the same pattern as team invitations
    if request:
        frontend_url = request.META.get('HTTP_FRONTEND_APP_URL', 'https://getpropulse.app')
    else:
        frontend_url = getattr(settings, 'FRONTEND_URL', 'https://getpropulse.app')
    
    project_id = update_details.get('project_id', '')
    
    # Get current timestamp using Django's timezone
    from django.utils import timezone
    
    # Use Django's timezone-aware datetime
    current_time = timezone.now()
    formatted_time = current_time.strftime("%B %d, %Y at %I:%M %p UTC")
    
    # Determine the specific email template based on update type
    if update_type == 'milestone_completed':
        return send_milestone_completed_email(
            client_email, client_name, project_name, update_details, 
            company_name, updater_name, frontend_url, project_id, formatted_time
        )
    elif update_type in ['subtask_completed', 'project_progress_update']:
        return send_project_progress_email(
            client_email, client_name, project_name, update_details, 
            company_name, updater_name, frontend_url, project_id, formatted_time
        )
    elif update_type == 'feedback_request':
        return send_feedback_request_email(
            client_email, client_name, project_name, update_details, 
            company_name, frontend_url, project_id, formatted_time
        )
    elif update_type == 'weekly_summary':
        return send_weekly_summary_email(
            client_email, client_name, project_name, update_details, 
            company_name, frontend_url, project_id
        )
    else:
        # Default template for other update types
        return send_general_project_update_email(
            client_email, client_name, project_name, update_type, update_details, 
            company_name, updater_name, frontend_url, project_id, formatted_time
        )


def send_milestone_completed_email(client_email, client_name, project_name, update_details, company_name, updater_name, frontend_url, project_id, formatted_time):
    """Send milestone completion notification matching the first screenshot template"""
    
    milestone_name = update_details.get('name', 'Milestone')
    milestone_date = update_details.get('date', formatted_time)
    project_progress = update_details.get('project_progress', 'XX')
    milestone_id = update_details.get('milestone_id', update_details.get('id', ''))
    
    subject = f"A Milestone Has Been Reached on {project_name}!"
    
    # Create deep link to specific milestone
    if milestone_id:
        project_access_url = f"{frontend_url}/projects/{project_id}?milestoneId={milestone_id}"
    else:
        project_access_url = f"{frontend_url}/projects/{project_id}"
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Milestone Completed - {project_name}</title>
    </head>
    <body style="margin: 0; padding: 0; background-color: #f8fafc; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;">
        <div style="max-width: 600px; margin: 0 auto; background-color: #ffffff;">
            
            <!-- Header with Logo -->
            <div style="background: linear-gradient(135deg, #6B46C1 0%, #8B5CF6 100%); padding: 40px 30px; text-align: center;">
                <img src="{logo_url}" alt="ProPulse" style="height: 60px; width: auto; margin-bottom: 20px;">
                <h1 style="color: #ffffff; margin: 0; font-size: 28px; font-weight: 600;">Milestone Completed!</h1>
            </div>
            
            <!-- Main Content -->
            <div style="padding: 40px 30px;">
                
                <!-- Greeting -->
                <p style="color: #1F2937; font-size: 18px; margin-bottom: 30px;">
                    Hi {client_name},
                </p>
                
                <!-- Main Message -->
                <p style="color: #4B5563; font-size: 16px; line-height: 1.6; margin-bottom: 30px;">
                    Great news! A milestone has just been completed for your project <strong>{project_name}</strong>.
                </p>
                
                <!-- Milestone Details Box -->
                <div style="background-color: #f8fafc; border: 1px solid #E5E7EB; border-radius: 8px; padding: 25px; margin: 30px 0;">
                    <div style="margin-bottom: 15px;">
                        <span style="color: #10B981; font-size: 18px; margin-right: 8px;">✓</span>
                        <strong style="color: #1F2937; font-size: 16px;">Milestone:</strong>
                        <span style="color: #4B5563; font-size: 16px; margin-left: 8px;">{milestone_name}</span>
                    </div>
                    <div style="margin-bottom: 15px;">
                        <span style="color: #6B7280; font-size: 16px; margin-right: 8px;">📅</span>
                        <strong style="color: #1F2937; font-size: 16px;">Completion Date:</strong>
                        <span style="color: #4B5563; font-size: 16px; margin-left: 8px;">{milestone_date}</span>
                    </div>
                    <div>
                        <span style="color: #6B46C1; font-size: 16px; margin-right: 8px;">📊</span>
                        <strong style="color: #1F2937; font-size: 16px;">Project Progress:</strong>
                        <span style="color: #4B5563; font-size: 16px; margin-left: 8px;">{project_progress}% Complete</span>
                    </div>
                </div>
                
                <!-- Next Steps -->
                <p style="color: #4B5563; font-size: 16px; line-height: 1.6; margin-bottom: 30px;">
                    You can view more details and next steps by logging into the app or replying directly if you have any questions.
                </p>
                
                <!-- CTA Button -->
                <div style="text-align: center; margin: 30px 0;">
                    <table cellpadding="0" cellspacing="0" border="0" style="margin: 0 auto;">
                        <tr>
                            <td style="background-color: #6B46C1; border-radius: 6px; text-align: center;">
                                <a href="{project_access_url}" style="display: inline-block; background-color: #6B46C1; color: #ffffff; text-decoration: none; padding: 14px 28px; border-radius: 6px; font-weight: 600; font-size: 16px;">View Project</a>
                            </td>
                        </tr>
                    </table>
                </div>
                
                <!-- Signature -->
                <p style="color: #4B5563; font-size: 16px; margin-top: 40px; margin-bottom: 10px;">
                    Thank you,
                </p>
                <p style="color: #4B5563; font-size: 16px; margin: 0;">
                    {company_name} via ProPulse
                </p>
                
            </div>
            
            <!-- Footer -->
            <div style="background-color: #f8fafc; padding: 30px; text-align: center; border-top: 1px solid #E5E7EB;">
                <p style="color: #6B7280; margin: 0; font-size: 14px;">
                    This milestone was completed by {updater_name} on {formatted_time}
                </p>
            </div>
            
        </div>
    </body>
    </html>
    """
    
    text_content = f"""Milestone Completed - {project_name}

Hi {client_name},

Great news! A milestone has just been completed for your project {project_name}.

Milestone: {milestone_name}
Completion Date: {milestone_date}
Project Progress: {project_progress}% Complete

You can view more details and next steps by logging into the app or replying directly if you have any questions.

View Project: {project_access_url}

Thank you,
{company_name} via ProPulse

This milestone was completed by {updater_name} on {formatted_time}"""
    
    return send_custom_email(client_email, client_name, subject, html_content, text_content)


def send_project_progress_email(client_email, client_name, project_name, update_details, company_name, updater_name, frontend_url, project_id, formatted_time):
    """Send project progress update email matching the second screenshot template"""
    
    completed_subtasks = update_details.get('completed_subtasks', [])
    project_progress = update_details.get('project_progress', 'XX')
    milestone_name = update_details.get('milestone_name', 'Current Milestone')
    notes = update_details.get('notes', '')
    
    subject = f"Project Progress Update - {project_name}"
    
    project_access_url = f"{frontend_url}/projects/{project_id}"
    
    # Build subtasks list
    subtasks_html = ""
    for subtask in completed_subtasks[:5]:  # Show up to 5 subtasks
        subtasks_html += f"<li style='color: #4B5563; margin-bottom: 8px;'>✓ {subtask}</li>"
    
    if len(completed_subtasks) > 5:
        subtasks_html += f"<li style='color: #6B7280; margin-bottom: 8px; font-style: italic;'>... and {len(completed_subtasks) - 5} more tasks completed</li>"
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Project Progress Update - {project_name}</title>
    </head>
    <body style="margin: 0; padding: 0; background-color: #f8fafc; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;">
        <div style="max-width: 600px; margin: 0 auto; background-color: #ffffff;">
            
            <!-- Header with Logo -->
            <div style="background: linear-gradient(135deg, #6B46C1 0%, #8B5CF6 100%); padding: 40px 30px; text-align: center;">
                <img src="{logo_url}" alt="ProPulse" style="height: 60px; width: auto; margin-bottom: 20px;">
                <h1 style="color: #ffffff; margin: 0; font-size: 28px; font-weight: 600;">Project Update</h1>
            </div>
            
            <!-- Main Content -->
            <div style="padding: 40px 30px;">
                
                <!-- Greeting -->
                <p style="color: #1F2937; font-size: 18px; margin-bottom: 30px;">
                    Hi {client_name},
                </p>
                
                <!-- Main Message -->
                <p style="color: #4B5563; font-size: 16px; line-height: 1.6; margin-bottom: 30px;">
                    There's been recent progress on your project <strong>{project_name}</strong>.<br>
                    Here are the latest updates:
                </p>
                
                <!-- Updates List -->
                <div style="background-color: #f8fafc; border: 1px solid #E5E7EB; border-radius: 8px; padding: 25px; margin: 30px 0;">
                    {f'<ul style="margin: 0; padding-left: 20px;">{subtasks_html}</ul>' if subtasks_html else '<p style="color: #4B5563; margin: 0;">Recent updates have been made to your project milestones.</p>'}
                    
                    {f'<div style="margin-top: 20px; padding-top: 20px; border-top: 1px solid #E5E7EB;"><strong style="color: #1F2937;">Notes:</strong><br><span style="color: #4B5563;">{notes}</span></div>' if notes else ''}
                </div>
                
                <!-- Progress Bar -->
                <div style="margin: 30px 0;">
                    <p style="color: #1F2937; font-size: 16px; margin-bottom: 10px;">
                        <strong>Your project is currently {project_progress}% complete.</strong>
                    </p>
                    <div style="background-color: #E5E7EB; border-radius: 10px; height: 10px; overflow: hidden;">
                        <div style="background-color: #10B981; height: 100%; width: {project_progress}%; border-radius: 10px;"></div>
                    </div>
                </div>
                
                <!-- Next Steps -->
                <p style="color: #4B5563; font-size: 16px; line-height: 1.6; margin-bottom: 30px;">
                    Log in to the app to see more, or simply reply to this email.
                </p>
                
                <!-- CTA Button -->
                <div style="text-align: center; margin: 30px 0;">
                    <table cellpadding="0" cellspacing="0" border="0" style="margin: 0 auto;">
                        <tr>
                            <td style="background-color: #6B46C1; border-radius: 6px; text-align: center;">
                                <a href="{project_access_url}" style="display: inline-block; background-color: #6B46C1; color: #ffffff; text-decoration: none; padding: 14px 28px; border-radius: 6px; font-weight: 600; font-size: 16px;">View Project</a>
                            </td>
                        </tr>
                    </table>
                </div>
                
                <!-- Signature -->
                <p style="color: #4B5563; font-size: 16px; margin-top: 40px; margin-bottom: 10px;">
                    Sincerely,
                </p>
                <p style="color: #4B5563; font-size: 16px; margin: 0;">
                    {company_name} via ProPulse
                </p>
                
            </div>
            
            <!-- Footer -->
            <div style="background-color: #f8fafc; padding: 30px; text-align: center; border-top: 1px solid #E5E7EB;">
                <p style="color: #6B7280; margin: 0; font-size: 14px;">
                    Updated by {updater_name} on {formatted_time}
                </p>
            </div>
            
        </div>
    </body>
    </html>
    """
    
    # Build text version of subtasks
    subtasks_text = ""
    for subtask in completed_subtasks:
        subtasks_text += f"- {subtask}\n"
    
    text_content = f"""Project Progress Update - {project_name}

Hi {client_name},

There's been recent progress on your project {project_name}.
Here are the latest updates:

{subtasks_text}
{f"Notes: {notes}" if notes else ""}

Your project is currently {project_progress}% complete.

Log in to the app to see more, or simply reply to this email.

View Project: {project_access_url}

Sincerely,
{company_name} via ProPulse

Updated by {updater_name} on {formatted_time}"""
    
    return send_custom_email(client_email, client_name, subject, html_content, text_content)


def send_feedback_request_email(client_email, client_name, project_name, update_details, company_name, frontend_url, project_id, formatted_time):
    """Send feedback request email matching the third screenshot template"""
    
    milestone_name = update_details.get('milestone_name', 'Recent Milestone')
    milestone_date = update_details.get('milestone_date', formatted_time)
    milestone_id = update_details.get('milestone_id', '')
    
    subject = f"Your Input is Requested on {project_name}"
    
    # Create deep link to specific milestone for feedback
    if milestone_id:
        project_access_url = f"{frontend_url}/projects/{project_id}?milestoneId={milestone_id}&feedback=true"
    else:
        project_access_url = f"{frontend_url}/projects/{project_id}"
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Feedback Requested - {project_name}</title>
    </head>
    <body style="margin: 0; padding: 0; background-color: #f8fafc; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;">
        <div style="max-width: 600px; margin: 0 auto; background-color: #ffffff;">
            
            <!-- Header with Logo -->
            <div style="background: linear-gradient(135deg, #6B46C1 0%, #8B5CF6 100%); padding: 40px 30px; text-align: center;">
                <img src="{logo_url}" alt="ProPulse" style="height: 60px; width: auto; margin-bottom: 20px;">
                <h1 style="color: #ffffff; margin: 0; font-size: 28px; font-weight: 600;">Feedback Requested</h1>
            </div>
            
            <!-- Main Content -->
            <div style="padding: 40px 30px;">
                
                <!-- Greeting -->
                <p style="color: #1F2937; font-size: 18px; margin-bottom: 30px;">
                    Hi {client_name},
                </p>
                
                <!-- Main Message -->
                <p style="color: #4B5563; font-size: 16px; line-height: 1.6; margin-bottom: 30px;">
                    {company_name} has invited you to leave feedback on the recent milestone for your project: <strong>{project_name}</strong>.
                </p>
                
                <!-- Milestone Details -->
                <div style="background-color: #f8fafc; border: 1px solid #E5E7EB; border-radius: 8px; padding: 25px; margin: 30px 0;">
                    <div style="margin-bottom: 15px;">
                        <strong style="color: #1F2937; font-size: 16px;">Milestone:</strong>
                        <span style="color: #4B5563; font-size: 16px; margin-left: 8px;">{milestone_name}</span>
                    </div>
                    <div>
                        <strong style="color: #1F2937; font-size: 16px;">Completion Date:</strong>
                        <span style="color: #4B5563; font-size: 16px; margin-left: 8px;">{milestone_date}</span>
                    </div>
                </div>
                
                <!-- Call to Action -->
                <p style="color: #4B5563; font-size: 16px; line-height: 1.6; margin-bottom: 30px;">
                    If you'd like to review the work and leave a comment, please click below to log into your dashboard:
                </p>
                
                <!-- CTA Button -->
                <div style="text-align: center; margin: 30px 0;">
                    <table cellpadding="0" cellspacing="0" border="0" style="margin: 0 auto;">
                        <tr>
                            <td style="background-color: #10B981; border-radius: 6px; text-align: center;">
                                <a href="{project_access_url}" style="display: inline-block; background-color: #10B981; color: #ffffff; text-decoration: none; padding: 14px 28px; border-radius: 6px; font-weight: 600; font-size: 16px;">Access Dashboard</a>
                            </td>
                        </tr>
                    </table>
                </div>
                
                <!-- Signature -->
                <p style="color: #4B5563; font-size: 16px; margin-top: 40px; margin-bottom: 10px;">
                    Thank you,
                </p>
                <p style="color: #4B5563; font-size: 16px; margin: 0;">
                    The ProPulse Team
                </p>
                
            </div>
            
            <!-- Footer -->
            <div style="background-color: #f8fafc; padding: 30px; text-align: center; border-top: 1px solid #E5E7EB;">
                <p style="color: #6B7280; margin: 0; font-size: 14px;">
                    Feedback requested on {formatted_time}
                </p>
            </div>
            
        </div>
    </body>
    </html>
    """
    
    text_content = f"""Feedback Requested - {project_name}

Hi {client_name},

{company_name} has invited you to leave feedback on the recent milestone for your project: {project_name}.

Milestone: {milestone_name}
Completion Date: {milestone_date}

If you'd like to review the work and leave a comment, please click below to log into your dashboard:

Access Dashboard: {project_access_url}

Thank you,
The ProPulse Team

Feedback requested on {formatted_time}"""
    
    return send_custom_email(client_email, client_name, subject, html_content, text_content)


def send_weekly_summary_email(client_email, client_name, project_name, update_details, company_name, frontend_url, project_id):
    """Send weekly summary email matching the fourth screenshot template"""
    
    project_progress = update_details.get('project_progress', 'XX')
    milestones_completed = update_details.get('milestones_completed', 0)
    next_milestone = update_details.get('next_milestone', 'Upcoming tasks')
    expected_completion = update_details.get('expected_completion', 'TBD')
    
    subject = f"Weekly Project Summary - {project_name}"
    
    project_access_url = f"{frontend_url}/projects/{project_id}"
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Weekly Summary - {project_name}</title>
    </head>
    <body style="margin: 0; padding: 0; background-color: #f8fafc; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;">
        <div style="max-width: 600px; margin: 0 auto; background-color: #ffffff;">
            
            <!-- Header with Logo -->
            <div style="background: linear-gradient(135deg, #6B46C1 0%, #8B5CF6 100%); padding: 40px 30px; text-align: center;">
                <img src="{logo_url}" alt="ProPulse" style="height: 60px; width: auto; margin-bottom: 20px;">
                <h1 style="color: #ffffff; margin: 0; font-size: 28px; font-weight: 600;">Weekly Summary</h1>
            </div>
            
            <!-- Main Content -->
            <div style="padding: 40px 30px;">
                
                <!-- Greeting -->
                <p style="color: #1F2937; font-size: 18px; margin-bottom: 30px;">
                    Hello {client_name},
                </p>
                
                <!-- Main Message -->
                <p style="color: #4B5563; font-size: 16px; line-height: 1.6; margin-bottom: 30px;">
                    Here's your weekly summary for <strong>{project_name}</strong>:
                </p>
                
                <!-- Summary Stats -->
                <div style="background-color: #f8fafc; border: 1px solid #E5E7EB; border-radius: 8px; padding: 25px; margin: 30px 0;">
                    <div style="margin-bottom: 15px;">
                        <strong style="color: #1F2937; font-size: 16px;">Progress:</strong>
                        <span style="color: #10B981; font-size: 16px; margin-left: 8px; font-weight: 600;">{project_progress}% Complete</span>
                    </div>
                    <div style="margin-bottom: 15px;">
                        <strong style="color: #1F2937; font-size: 16px;">Milestones Completed:</strong>
                        <span style="color: #4B5563; font-size: 16px; margin-left: 8px;">{milestones_completed}</span>
                    </div>
                    <div style="margin-bottom: 15px;">
                        <strong style="color: #1F2937; font-size: 16px;">Next Steps:</strong>
                        <span style="color: #4B5563; font-size: 16px; margin-left: 8px;">{next_milestone}</span>
                    </div>
                    <div>
                        <strong style="color: #1F2937; font-size: 16px;">Expected Completion:</strong>
                        <span style="color: #4B5563; font-size: 16px; margin-left: 8px;">{expected_completion}</span>
                    </div>
                </div>
                
                <!-- Message -->
                <p style="color: #4B5563; font-size: 16px; line-height: 1.6; margin-bottom: 30px;">
                    As always, you can log into the app to view full details or message the team.
                </p>
                
                <!-- CTA Button -->
                <div style="text-align: center; margin: 30px 0;">
                    <table cellpadding="0" cellspacing="0" border="0" style="margin: 0 auto;">
                        <tr>
                            <td style="background-color: #6B46C1; border-radius: 6px; text-align: center;">
                                <a href="{project_access_url}" style="display: inline-block; background-color: #6B46C1; color: #ffffff; text-decoration: none; padding: 14px 28px; border-radius: 6px; font-weight: 600; font-size: 16px;">View Project</a>
                            </td>
                        </tr>
                    </table>
                </div>
                
                <!-- Closing -->
                <p style="color: #4B5563; font-size: 16px; margin-top: 40px; margin-bottom: 0;">
                    Have a great week ahead!
                </p>
                
            </div>
            
            <!-- Footer -->
            <div style="background-color: #f8fafc; padding: 30px; text-align: center; border-top: 1px solid #E5E7EB;">
                <p style="color: #6B7280; margin: 0; font-size: 14px;">
                    Weekly summary for {project_name} from {company_name}
                </p>
            </div>
            
        </div>
    </body>
    </html>
    """
    
    text_content = f"""Weekly Project Summary - {project_name}

Hello {client_name},

Here's your weekly summary for {project_name}:

Progress: {project_progress}% Complete
Milestones Completed: {milestones_completed}
Next Steps: {next_milestone}
Expected Completion: {expected_completion}

As always, you can log into the app to view full details or message the team.

View Project: {project_access_url}

Have a great week ahead!

Weekly summary for {project_name} from {company_name}"""
    
    return send_custom_email(client_email, client_name, subject, html_content, text_content)


def send_general_project_update_email(client_email, client_name, project_name, update_type, update_details, company_name, updater_name, frontend_url, project_id, formatted_time):
    """Send general project update email for other update types"""
    
    # Determine update type messaging
    if update_type == 'milestone_added':
        subject = f"New milestone added to {project_name} - ProPulse Update"
        update_title = "New Milestone Added"
        update_message = f"A new milestone has been added to your project: <strong>{update_details.get('name', 'Untitled Milestone')}</strong>"
        icon = "🎯"
    elif update_type == 'milestone_removed':
        subject = f"Milestone removed from {project_name} - ProPulse Update"
        update_title = "Milestone Removed"
        update_message = f"A milestone has been removed from your project: <strong>{update_details.get('name', 'Removed Milestone')}</strong>"
        icon = "🗑️"
    elif update_type == 'milestone_uncompleted':
        subject = f"Milestone status changed in {project_name} - ProPulse Update"
        update_title = "Milestone Reopened"
        update_message = f"Milestone <strong>{update_details.get('name', 'Milestone')}</strong> has been reopened and is now pending."
        icon = "🔄"
    elif update_type == 'subtask_added':
        subject = f"New tasks added to {project_name} - ProPulse Update"
        update_title = "New Tasks Added"
        update_message = f"New tasks have been added to milestone: <strong>{update_details.get('milestone_name', 'Milestone')}</strong>"
        icon = "📝"
    elif update_type == 'subtask_removed':
        subject = f"Tasks removed from {project_name} - ProPulse Update"
        update_title = "Tasks Removed"
        update_message = f"Tasks have been removed from milestone: <strong>{update_details.get('milestone_name', 'Milestone')}</strong>"
        icon = "🗑️"
    elif update_type == 'subtask_uncompleted':
        subject = f"Task status changed in {project_name} - ProPulse Update"
        update_title = "Tasks Reopened"
        update_message = f"Tasks have been reopened in milestone: <strong>{update_details.get('milestone_name', 'Milestone')}</strong>"
        icon = "🔄"
    elif update_type == 'milestone_updated':
        subject = f"Milestone updated in {project_name} - ProPulse Update"
        update_title = "Milestone Updated"
        changes = update_details.get('changes', [])
        change_text = ', '.join(changes[:2])  # Show first 2 changes
        if len(changes) > 2:
            change_text += f" and {len(changes) - 2} more changes"
        update_message = f"Milestone <strong>{update_details.get('name', 'Milestone')}</strong> has been updated: {change_text}"
        # Add project progress if available
        project_progress = update_details.get('project_progress')
        if project_progress is not None:
            update_message += f". Project progress is now <strong>{project_progress}%</strong>"
        icon = "✏️"
    elif update_type == 'subtask_updated':
        subject = f"Tasks updated in {project_name} - ProPulse Update"
        update_title = "Tasks Updated"
        subtasks_count = update_details.get('subtasks_count', 1)
        update_message = f"{subtasks_count} task{'s' if subtasks_count > 1 else ''} updated in milestone: <strong>{update_details.get('milestone_name', 'Milestone')}</strong>"
        icon = "✏️"
    else:
        subject = f"Project update for {project_name} - ProPulse"
        update_title = "Project Update"
        update_message = f"There has been an update to your project: <strong>{project_name}</strong>"
        icon = "📢"
    
    # Create specific deep link based on update type
    if update_type in ['milestone_added', 'milestone_completed', 'milestone_uncompleted', 'milestone_updated']:
        milestone_id = update_details.get('milestone_id', update_details.get('id', ''))
        if milestone_id:
            project_access_url = f"{frontend_url}/projects/{project_id}?milestoneId={milestone_id}"
            access_instructions = f"This update means your project is progressing as planned. Click the button below to view the updated milestone: <strong>{update_details.get('name', 'Milestone')}</strong>"
        else:
            project_access_url = f"{frontend_url}/projects/{project_id}"
            access_instructions = "This update means your project is progressing as planned. Click the button below to view the milestone in your project."
    elif update_type == 'milestone_removed':
        # For removed milestones, just go to the project page since the specific milestone no longer exists
        project_access_url = f"{frontend_url}/projects/{project_id}"
        access_instructions = "This update means your project is progressing as planned. Click the button below to view your project milestones."
    elif update_type in ['subtask_added', 'subtask_completed', 'subtask_uncompleted', 'subtask_removed', 'subtask_updated']:
        milestone_id = update_details.get('milestone_id', '')
        if milestone_id:
            project_access_url = f"{frontend_url}/projects/{project_id}?milestoneId={milestone_id}"
            access_instructions = f"This update means your project is progressing as planned. Click the button below to view the updated tasks in milestone: <strong>{update_details.get('milestone_name', 'Milestone')}</strong>"
        else:
            project_access_url = f"{frontend_url}/projects/{project_id}"
            access_instructions = "This update means your project is progressing as planned. Click the button below to view the tasks in your project."
    else:
        # General project update
        if project_id:
            project_access_url = f"{frontend_url}/projects/{project_id}"
            access_instructions = "This update means your project is progressing as planned. Click the button below to view your project updates and track progress."
        else:
            project_access_url = f"{frontend_url}/login"
            access_instructions = "This update means your project is progressing as planned. Click the button below to log in and view your projects."
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>{update_title} - {project_name}</title>
    </head>
    <body style="margin: 0; padding: 0; background-color: #f8fafc; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;">
        <div style="max-width: 600px; margin: 0 auto; background-color: #ffffff;">
            
            <!-- Header with Logo -->
            <div style="background: linear-gradient(135deg, #6B46C1 0%, #8B5CF6 100%); padding: 40px 30px; text-align: center;">
                <img src="{logo_url}" alt="ProPulse" style="height: 60px; width: auto; margin-bottom: 20px;">
                <h1 style="color: #ffffff; margin: 0; font-size: 28px; font-weight: 600;">{icon} {update_title}</h1>
            </div>
            
            <!-- Main Content -->
            <div style="padding: 40px 30px;">
                
                <!-- Greeting -->
                <p style="color: #1F2937; font-size: 18px; margin-bottom: 30px;">
                    Hello {client_name},
                </p>
                
                <!-- Update Message Card -->
                <div style="background-color: #f8fafc; border-left: 4px solid #6B46C1; border-radius: 0 8px 8px 0; padding: 20px; margin: 20px 0; font-size: 16px; line-height: 1.6; color: #4B5563;">
                    {update_message} on project <strong>{project_name}</strong> by <strong>{company_name}</strong> team member <strong>{updater_name}</strong> at <strong>{formatted_time}</strong>.
                </div>
                
                <!-- Access Instructions -->
                <p style="color: #4B5563; font-size: 16px; margin: 25px 0;">
                    {access_instructions}
                </p>
                
                <!-- Button -->
                <div style="text-align: center; margin: 30px 0;">
                    <table cellpadding="0" cellspacing="0" border="0" style="margin: 0 auto;">
                        <tr>
                            <td style="background-color: #6B46C1; border-radius: 6px; text-align: center;">
                                <a href="{project_access_url}" style="display: inline-block; background-color: #6B46C1; color: #ffffff; text-decoration: none; padding: 14px 28px; border-radius: 6px; font-weight: 600; font-size: 16px;">View Update</a>
                            </td>
                        </tr>
                    </table>
                </div>
                
                <!-- Button Instructions -->
                <p style="color: #6B7280; font-size: 14px; margin: 15px 0; text-align: center;">
                    Click the button above to view your project milestones.
                </p>
                
                <!-- Stay Involved Section -->
                <div style="background-color: #fef3c7; border-left: 4px solid #f59e0b; border-radius: 6px; padding: 16px; margin: 20px 0; font-size: 14px;">
                    <strong>💡 Stay Involved</strong><br>
                    As a client team member, you can view project progress, provide feedback, and communicate directly with your project team through ProPulse.
                </div>
                
            </div>
            
            <!-- Footer -->
            <div style="background-color: #f8fafc; padding: 30px; text-align: center; border-top: 1px solid #e5e7eb;">
                <p style="color: #6b7280; margin: 0 0 15px 0; font-size: 14px;">
                    This notification was sent by <strong>ProPulse</strong>. You're receiving this because you're a client on the <strong>{project_name}</strong> project.
                </p>
                <p style="color: #6b7280; margin: 0; font-size: 14px;">
                    ProPulse helps teams stay organized and track projects in real time.
                </p>
            </div>
            
        </div>
    </body>
    </html>
    """
    
    # Simple text version
    text_content = f"""{update_title} - {project_name}

Hello {client_name},

{update_message} on project {project_name} by {company_name} team member {updater_name} at {formatted_time}.

VIEW PROJECT UPDATE:
{project_access_url}

Click the link above to view the full details and track your project progress.

This notification was sent by ProPulse. You're receiving this because you're a client on the {project_name} project."""
    
    return send_custom_email(client_email, client_name, subject, html_content, text_content)


def send_message_notification_email(recipient_email, recipient_name, sender_first_name, message_preview, conversation_type, conversation_name=None, frontend_url=None):
    """
    Send email notification when a user receives a new message (LinkedIn style).
    
    Args:
        recipient_email: Email of the message recipient
        recipient_name: Name of the recipient
        sender_first_name: First name of the message sender
        message_preview: Preview text of the message (first 100 chars)
        conversation_type: Type of conversation ('direct_message' or 'project_room')
        conversation_name: Name of the conversation (for project rooms)
        frontend_url: Frontend URL for the message link
    """
    # Get logo URL
    get_logo_url()
    
    # Build subject (LinkedIn style)
    subject = f"{sender_first_name} sent you a message"
    
    # Build conversation context
    if conversation_type == 'project_room' and conversation_name:
        conversation_context = f"in {conversation_name}"
    else:
        conversation_context = ""
    
    # Truncate message preview if too long
    if len(message_preview) > 150:
        message_preview = message_preview[:147] + "..."
    
    # Build frontend URL for message
    if not frontend_url:
        frontend_url = getattr(settings, 'FRONTEND_URL', 'https://getpropulse.app')
    
    message_url = f"{frontend_url}/messages"
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>{subject}</title>
    </head>
    <body style="margin: 0; padding: 0; background-color: #f8fafc; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;">
        <div style="max-width: 600px; margin: 0 auto; background-color: #ffffff; box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);">
            
            <!-- Header with Logo -->
            <div style="background: linear-gradient(135deg, #6B46C1 0%, #8B5CF6 100%); padding: 40px 30px; text-align: center;">
                <img src="{logo_url}" alt="ProPulse" style="height: 60px; width: auto; margin-bottom: 20px;">
            </div>
            
            <!-- Main Content -->
            <div style="padding: 40px 30px;">
                
                <!-- Greeting -->
                <p style="color: #1F2937; font-size: 18px; margin-bottom: 20px; font-weight: 600;">
                    Hello {recipient_name},
                </p>
                
                <!-- Message Notification -->
                <div style="background-color: #f8fafc; border-left: 4px solid #6B46C1; padding: 20px; margin: 25px 0; border-radius: 0 8px 8px 0;">
                    <p style="color: #1F2937; font-size: 16px; margin: 0 0 10px 0; font-weight: 600;">
                        {sender_first_name} sent you a message {conversation_context}
                    </p>
                    <p style="color: #4B5563; font-size: 15px; line-height: 1.6; margin: 0; font-style: italic;">
                        "{message_preview}"
                    </p>
                </div>
                
                <!-- CTA Button -->
                <div style="text-align: center; margin: 30px 0;">
                    <a href="{message_url}" style="display: inline-block; background-color: #6B46C1; color: #ffffff; text-decoration: none; padding: 14px 28px; border-radius: 6px; font-weight: 600; font-size: 16px;">
                        View Message
                    </a>
                </div>
                
                <!-- Closing -->
                <p style="color: #4B5563; font-size: 16px; margin-top: 30px; margin-bottom: 0; line-height: 1.6;">
                    You're receiving this notification because you have an active conversation on ProPulse.
                </p>
                
            </div>
            
            <!-- Footer -->
            <div style="background-color: #f8fafc; padding: 30px; text-align: center; border-top: 1px solid #E5E7EB;">
                <p style="color: #6B7280; margin: 0 0 15px 0; font-size: 14px;">
                    <strong>Best regards,</strong><br>
                    The ProPulse Team
                </p>
                
                <div style="margin-top: 20px;">
                    <div style="display: inline-block; margin: 0 10px;">
                        <img src="{logo_url}" alt="ProPulse" style="height: 40px; width: auto;">
                        <span style="font-size: 12px; color: #6B46C1; font-weight: 600; display: block; margin-top: 5px;">ProPulse</span>
                    </div>
                </div>
            </div>
            
        </div>
    </body>
    </html>
    """
    
    text_content = f"""Hello {recipient_name},

{sender_first_name} sent you a message {conversation_context}

"{message_preview}"

View your message: {message_url}

You're receiving this notification because you have an active conversation on ProPulse.

Best regards,
The ProPulse Team"""
    
    return send_custom_email(recipient_email, recipient_name, subject, html_content, text_content)


def send_payment_successful_email(user, plan_name, amount):
    """Send email when payment is successful"""
    subject = f"Payment Successful - Welcome to {plan_name} Plan!"
    
    get_logo_url()
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Payment Successful</title>
    </head>
    <body style="margin: 0; padding: 0; background-color: #f8fafc; font-family: Arial, sans-serif;">
        <div style="max-width: 600px; margin: 0 auto; background-color: #ffffff; box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);">
            <!-- Header -->
            <div style="background: linear-gradient(135deg, #6B46C1 0%, #8B5CF6 100%); padding: 40px 30px; text-align: center;">
                <img src="{logo_url}" alt="ProPulse" style="height: 60px; width: auto; margin-bottom: 20px;">
                <h1 style="color: #ffffff; margin: 0; font-size: 28px; font-weight: 300;">Payment Successful!</h1>
            </div>
            
            <!-- Main Content -->
            <div style="padding: 40px 30px;">
                <h2 style="color: #1f2937; margin-bottom: 20px; font-size: 24px;">Thank you, {user.first_name}!</h2>
                
                <p style="color: #4b5563; line-height: 1.6; margin-bottom: 20px; font-size: 16px;">
                    Your payment has been processed successfully. Your subscription to the <strong style="color: #6B46C1;">{plan_name}</strong> plan is now active.
                </p>
                
                <div style="background-color: #f0fdf4; border-left: 4px solid #10b981; padding: 20px; margin: 25px 0; border-radius: 0 8px 8px 0;">
                    <h3 style="color: #1f2937; margin-top: 0; margin-bottom: 15px; font-size: 18px;">✅ Subscription Details:</h3>
                    <p style="color: #4b5563; margin: 0; line-height: 1.6;">
                        <strong>Plan:</strong> {plan_name}<br>
                        <strong>Amount:</strong> ${amount:.2f}/month<br>
                        <strong>Status:</strong> Active
                    </p>
                </div>
                
                <p style="color: #4b5563; line-height: 1.6; margin-bottom: 0; font-size: 16px;">
                    You now have full access to all features included in your plan. If you have any questions, feel free to reach out to our support team.
                </p>
            </div>
            
            <!-- Footer -->
            <div style="background-color: #f8fafc; padding: 30px; text-align: center; border-top: 1px solid #e5e7eb;">
                <p style="color: #6b7280; margin: 0 0 15px 0; font-size: 14px;">
                    <strong>Best regards,</strong><br>
                    The ProPulse Team
                </p>
                <div style="margin-top: 20px;">
                    <img src="{logo_url}" alt="ProPulse" style="height: 40px; width: auto;">
                    <span style="font-size: 12px; color: #6B46C1; font-weight: 600; display: block; margin-top: 5px;">ProPulse</span>
                </div>
            </div>
        </div>
    </body>
    </html>
    """
    
    text_content = f"""Thank you, {user.first_name}!

Your payment has been processed successfully. Your subscription to the {plan_name} plan is now active.

Subscription Details:
Plan: {plan_name}
Amount: ${amount:.2f}/month
Status: Active

You now have full access to all features included in your plan.

Best regards,
The ProPulse Team"""
    
    return send_custom_email(
        to_email=user.email,
        to_name=f"{user.first_name} {user.last_name}",
        subject=subject,
        html_content=html_content,
        text_content=text_content
    )


def send_payment_failed_email(user, plan_name, retry_date=None):
    """Send email when payment fails"""
    subject = "Payment Failed - Action Required"
    
    get_logo_url()
    
    retry_info = ""
    if retry_date:
        retry_info = f"<p style='color: #92400e; margin: 0; line-height: 1.6;'><strong>Next retry:</strong> {retry_date}</p>"
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Payment Failed</title>
    </head>
    <body style="margin: 0; padding: 0; background-color: #f8fafc; font-family: Arial, sans-serif;">
        <div style="max-width: 600px; margin: 0 auto; background-color: #ffffff; box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);">
            <!-- Header -->
            <div style="background: linear-gradient(135deg, #dc2626 0%, #ef4444 100%); padding: 40px 30px; text-align: center;">
                <img src="{logo_url}" alt="ProPulse" style="height: 60px; width: auto; margin-bottom: 20px;">
                <h1 style="color: #ffffff; margin: 0; font-size: 28px; font-weight: 300;">Payment Failed</h1>
            </div>
            
            <!-- Main Content -->
            <div style="padding: 40px 30px;">
                <h2 style="color: #1f2937; margin-bottom: 20px; font-size: 24px;">Action Required, {user.first_name}</h2>
                
                <p style="color: #4b5563; line-height: 1.6; margin-bottom: 20px; font-size: 16px;">
                    We were unable to process your payment for your <strong style="color: #6B46C1;">{plan_name}</strong> subscription. Your subscription is currently on hold.
                </p>
                
                <div style="background-color: #fef2f2; border-left: 4px solid #dc2626; padding: 20px; margin: 25px 0; border-radius: 0 8px 8px 0;">
                    <h3 style="color: #1f2937; margin-top: 0; margin-bottom: 15px; font-size: 18px;">⚠️ What You Need to Do:</h3>
                    <p style="color: #4b5563; margin: 0 0 10px 0; line-height: 1.6;">
                        1. Update your payment method in your account settings<br>
                        2. Ensure your card has sufficient funds<br>
                        3. Check that your card hasn't expired
                    </p>
                    {retry_info}
                </div>
                
                <div style="background: linear-gradient(135deg, #6B46C1 0%, #8B5CF6 100%); padding: 25px; border-radius: 12px; text-align: center; margin: 30px 0;">
                    <p style="color: #ffffff; margin: 0; line-height: 1.5; font-size: 16px;">
                        <strong>Update your payment method now</strong> to restore your subscription and avoid service interruption.
                    </p>
                </div>
                
                <p style="color: #4b5563; line-height: 1.6; margin-bottom: 0; font-size: 16px;">
                    If you need assistance, please contact our support team. We're here to help!
                </p>
            </div>
            
            <!-- Footer -->
            <div style="background-color: #f8fafc; padding: 30px; text-align: center; border-top: 1px solid #e5e7eb;">
                <p style="color: #6b7280; margin: 0 0 15px 0; font-size: 14px;">
                    <strong>Best regards,</strong><br>
                    The ProPulse Team
                </p>
                <div style="margin-top: 20px;">
                    <img src="{logo_url}" alt="ProPulse" style="height: 40px; width: auto;">
                    <span style="font-size: 12px; color: #6B46C1; font-weight: 600; display: block; margin-top: 5px;">ProPulse</span>
                </div>
            </div>
        </div>
    </body>
    </html>
    """
    
    text_content = f"""Action Required, {user.first_name}

We were unable to process your payment for your {plan_name} subscription. Your subscription is currently on hold.

What You Need to Do:
1. Update your payment method in your account settings
2. Ensure your card has sufficient funds
3. Check that your card hasn't expired

Update your payment method now to restore your subscription and avoid service interruption.

If you need assistance, please contact our support team.

Best regards,
The ProPulse Team"""
    
    return send_custom_email(
        to_email=user.email,
        to_name=f"{user.first_name} {user.last_name}",
        subject=subject,
        html_content=html_content,
        text_content=text_content
    )


def send_trial_ending_email(user, plan_name, days_remaining):
    """Send email when trial is ending soon"""
    subject = f"Your {plan_name} Trial Ends in {days_remaining} Days"
    
    get_logo_url()
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Trial Ending Soon</title>
    </head>
    <body style="margin: 0; padding: 0; background-color: #f8fafc; font-family: Arial, sans-serif;">
        <div style="max-width: 600px; margin: 0 auto; background-color: #ffffff; box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);">
            <!-- Header -->
            <div style="background: linear-gradient(135deg, #f59e0b 0%, #fbbf24 100%); padding: 40px 30px; text-align: center;">
                <img src="{logo_url}" alt="ProPulse" style="height: 60px; width: auto; margin-bottom: 20px;">
                <h1 style="color: #ffffff; margin: 0; font-size: 28px; font-weight: 300;">Trial Ending Soon</h1>
            </div>
            
            <!-- Main Content -->
            <div style="padding: 40px 30px;">
                <h2 style="color: #1f2937; margin-bottom: 20px; font-size: 24px;">Hi {user.first_name},</h2>
                
                <p style="color: #4b5563; line-height: 1.6; margin-bottom: 20px; font-size: 16px;">
                    Your free trial for the <strong style="color: #6B46C1;">{plan_name}</strong> plan will end in <strong>{days_remaining} day{'s' if days_remaining != 1 else ''}</strong>.
                </p>
                
                <div style="background-color: #fef3c7; border-left: 4px solid #f59e0b; padding: 20px; margin: 25px 0; border-radius: 0 8px 8px 0;">
                    <h3 style="color: #1f2937; margin-top: 0; margin-bottom: 15px; font-size: 18px;">⏰ What Happens Next:</h3>
                    <p style="color: #92400e; margin: 0; line-height: 1.6;">
                        After your trial ends, your subscription will automatically convert to the <strong>Basic Plan</strong> ($16/month) and your card will be charged.
                    </p>
                </div>
                
                <div style="background: linear-gradient(135deg, #6B46C1 0%, #8B5CF6 100%); padding: 25px; border-radius: 12px; text-align: center; margin: 30px 0;">
                    <p style="color: #ffffff; margin: 0; line-height: 1.5; font-size: 16px;">
                        <strong>No action needed!</strong> Your subscription will continue automatically. You can upgrade, downgrade, or cancel anytime before the trial ends.
                    </p>
                </div>
                
                <p style="color: #4b5563; line-height: 1.6; margin-bottom: 0; font-size: 16px;">
                    Thank you for trying ProPulse! We hope you're enjoying the platform.
                </p>
            </div>
            
            <!-- Footer -->
            <div style="background-color: #f8fafc; padding: 30px; text-align: center; border-top: 1px solid #e5e7eb;">
                <p style="color: #6b7280; margin: 0 0 15px 0; font-size: 14px;">
                    <strong>Best regards,</strong><br>
                    The ProPulse Team
                </p>
                <div style="margin-top: 20px;">
                    <img src="{logo_url}" alt="ProPulse" style="height: 40px; width: auto;">
                    <span style="font-size: 12px; color: #6B46C1; font-weight: 600; display: block; margin-top: 5px;">ProPulse</span>
                </div>
            </div>
        </div>
    </body>
    </html>
    """
    
    text_content = f"""Hi {user.first_name},

Your free trial for the {plan_name} plan will end in {days_remaining} day{'s' if days_remaining != 1 else ''}.

What Happens Next:
After your trial ends, your subscription will automatically convert to the Basic Plan ($16/month) and your card will be charged.

No action needed! Your subscription will continue automatically. You can upgrade, downgrade, or cancel anytime before the trial ends.

Thank you for trying ProPulse!

Best regards,
The ProPulse Team"""
    
    return send_custom_email(
        to_email=user.email,
        to_name=f"{user.first_name} {user.last_name}",
        subject=subject,
        html_content=html_content,
        text_content=text_content
    )


def send_trial_converted_email(user):
    """Send email when trial converts to Basic plan"""
    subject = "Your Trial Has Ended - Welcome to Basic Plan!"
    
    get_logo_url()
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Trial Converted</title>
    </head>
    <body style="margin: 0; padding: 0; background-color: #f8fafc; font-family: Arial, sans-serif;">
        <div style="max-width: 600px; margin: 0 auto; background-color: #ffffff; box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);">
            <!-- Header -->
            <div style="background: linear-gradient(135deg, #6B46C1 0%, #8B5CF6 100%); padding: 40px 30px; text-align: center;">
                <img src="{logo_url}" alt="ProPulse" style="height: 60px; width: auto; margin-bottom: 20px;">
                <h1 style="color: #ffffff; margin: 0; font-size: 28px; font-weight: 300;">Trial Converted!</h1>
            </div>
            
            <!-- Main Content -->
            <div style="padding: 40px 30px;">
                <h2 style="color: #1f2937; margin-bottom: 20px; font-size: 24px;">Welcome to Basic Plan, {user.first_name}!</h2>
                
                <p style="color: #4b5563; line-height: 1.6; margin-bottom: 20px; font-size: 16px;">
                    Your free trial has ended and your subscription has been automatically converted to the <strong style="color: #6B46C1;">Basic Plan</strong> ($16/month).
                </p>
                
                <div style="background-color: #f0fdf4; border-left: 4px solid #10b981; padding: 20px; margin: 25px 0; border-radius: 0 8px 8px 0;">
                    <h3 style="color: #1f2937; margin-top: 0; margin-bottom: 15px; font-size: 18px;">✅ Your Subscription:</h3>
                    <p style="color: #4b5563; margin: 0; line-height: 1.6;">
                        <strong>Plan:</strong> Basic<br>
                        <strong>Price:</strong> $16/month<br>
                        <strong>Status:</strong> Active
                    </p>
                </div>
                
                <p style="color: #4b5563; line-height: 1.6; margin-bottom: 0; font-size: 16px;">
                    You can upgrade to Pro or Enterprise anytime from your account settings. Thank you for being part of ProPulse!
                </p>
            </div>
            
            <!-- Footer -->
            <div style="background-color: #f8fafc; padding: 30px; text-align: center; border-top: 1px solid #e5e7eb;">
                <p style="color: #6b7280; margin: 0 0 15px 0; font-size: 14px;">
                    <strong>Best regards,</strong><br>
                    The ProPulse Team
                </p>
                <div style="margin-top: 20px;">
                    <img src="{logo_url}" alt="ProPulse" style="height: 40px; width: auto;">
                    <span style="font-size: 12px; color: #6B46C1; font-weight: 600; display: block; margin-top: 5px;">ProPulse</span>
                </div>
            </div>
        </div>
    </body>
    </html>
    """
    
    text_content = f"""Welcome to Basic Plan, {user.first_name}!

Your free trial has ended and your subscription has been automatically converted to the Basic Plan ($16/month).

Your Subscription:
Plan: Basic
Price: $16/month
Status: Active

You can upgrade to Pro or Enterprise anytime from your account settings.

Thank you for being part of ProPulse!

Best regards,
The ProPulse Team"""
    
    return send_custom_email(
        to_email=user.email,
        to_name=f"{user.first_name} {user.last_name}",
        subject=subject,
        html_content=html_content,
        text_content=text_content
    )
