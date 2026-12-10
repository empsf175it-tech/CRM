import secrets
from datetime import timedelta

import pyotp
from django.conf import settings
from django.contrib.auth import authenticate, login as django_login, logout as django_logout
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import (
    CRMPermission,
    EmailVerificationToken,
    LoginHistory,
    PasswordResetToken,
    Role,
    User,
    UserPreference,
    UserSession,
)
from apps.accounts.serializers import (
    CRMPermissionSerializer,
    ChangePasswordSerializer,
    ForgotPasswordSerializer,
    LoginHistorySerializer,
    LoginSerializer,
    RegisterSerializer,
    ResetPasswordSerializer,
    RoleSerializer,
    UserPreferenceSerializer,
    UserSerializer,
    UserSessionSerializer,
)
from apps.accounts.services import ensure_system_permissions_and_roles
from apps.companies.models import Branch, Company
from apps.core.audit import get_client_ip, record_audit_log
from apps.core.permissions import HasModulePermission


def _parse_user_agent(ua: str):
    ua_lower = (ua or "").lower()
    browser = "Browser"
    if "edg" in ua_lower:
        browser = "Microsoft Edge"
    elif "chrome" in ua_lower:
        browser = "Google Chrome"
    elif "firefox" in ua_lower:
        browser = "Mozilla Firefox"
    elif "safari" in ua_lower:
        browser = "Safari"

    os_name = "Unknown OS"
    if "windows" in ua_lower:
        os_name = "Windows"
    elif "mac os" in ua_lower or "macintosh" in ua_lower:
        os_name = "macOS"
    elif "android" in ua_lower:
        os_name = "Android"
    elif "iphone" in ua_lower or "ipad" in ua_lower:
        os_name = "iOS"
    elif "linux" in ua_lower:
        os_name = "Linux"

    return browser, os_name, f"{browser} on {os_name}"


class RegisterView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    @transaction.atomic
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        roles = ensure_system_permissions_and_roles()

        company = Company.objects.create(
            name=data["company_name"],
            industry=data.get("industry", "Technology"),
            email=data["email"],
            phone=data.get("phone", ""),
        )
        branch = Branch.objects.create(
            company=company,
            name="Headquarters",
            code="HQ",
            is_headquarters=True,
        )

        # Create default sales pipeline & stages for the new company
        from apps.deals.services import create_default_pipeline_for_company

        create_default_pipeline_for_company(company)

        user = User.objects.create_user(
            email=data["email"],
            password=data["password"],
            first_name=data["first_name"],
            last_name=data["last_name"],
            phone=data.get("phone", ""),
            company=company,
            branch=branch,
            role=roles.get("company_admin"),
            role_slug="company_admin",
            is_active=True,
            is_email_verified=False,
        )
        UserPreference.objects.get_or_create(user=user)

        vtoken = EmailVerificationToken.create_for_user(user)
        verify_url = f"{settings.FRONTEND_URL}/api/auth/verify-email/?token={vtoken.token}"
        send_mail(
            subject="Verify your Meridian CRM account",
            message=f"Welcome to Meridian CRM, {user.full_name}!\nVerify your email: {verify_url}",
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=True,
        )

        refresh = RefreshToken.for_user(user)
        django_login(request, user, backend="django.contrib.auth.backends.ModelBackend")

        ua = request.META.get("HTTP_USER_AGENT", "")
        browser, os_name, device_name = _parse_user_agent(ua)
        session = UserSession.objects.create(
            user=user,
            session_token=secrets.token_urlsafe(32),
            device_name=device_name,
            browser=browser,
            os_name=os_name,
            ip_address=get_client_ip(request),
            user_agent=ua[:512],
            expires_at=timezone.now() + timedelta(days=7),
        )

        record_audit_log(
            action="create",
            resource_type="User",
            resource_id=user.id,
            resource_name=user.email,
            user=user,
            company=company,
            request=request,
        )

        return Response(
            {
                "detail": "Account registered successfully. Verification email dispatched.",
                "user": UserSerializer(user).data,
                "tokens": {
                    "access": str(refresh.access_token),
                    "refresh": str(refresh),
                },
                "session_id": str(session.id),
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].lower()
        password = serializer.validated_data["password"]
        otp_code = (serializer.validated_data.get("otp_code") or "").strip()

        ip = get_client_ip(request)
        ua = request.META.get("HTTP_USER_AGENT", "")
        browser, os_name, device_name = _parse_user_agent(ua)

        existing = User.objects.filter(email__iexact=email).first()
        if existing and existing.is_locked():
            LoginHistory.objects.create(
                user=existing,
                email_attempted=email,
                success=False,
                failure_reason="Account temporarily locked due to failed login attempts",
                ip_address=ip,
                user_agent=ua[:512],
                device_info=device_name,
            )
            return Response(
                {
                    "detail": "Account temporarily locked after repeated failed attempts. Please try again later.",
                },
                status=status.HTTP_423_LOCKED,
            )

        user = authenticate(request, username=email, password=password)
        if not user:
            if existing:
                existing.failed_login_attempts += 1
                if existing.failed_login_attempts >= getattr(settings, "MAX_LOGIN_ATTEMPTS", 5):
                    existing.locked_until = timezone.now() + timedelta(
                        minutes=getattr(settings, "LOGIN_LOCKOUT_MINUTES", 15)
                    )
                existing.save(update_fields=["failed_login_attempts", "locked_until"])
            LoginHistory.objects.create(
                user=existing,
                email_attempted=email,
                success=False,
                failure_reason="Invalid credentials",
                ip_address=ip,
                user_agent=ua[:512],
                device_info=device_name,
            )
            record_audit_log(
                action="login_failed",
                resource_type="Auth",
                resource_name=email,
                user=existing,
                company=existing.company if existing else None,
                request=request,
            )
            return Response(
                {"detail": "Invalid email or password."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        if not user.is_active:
            return Response(
                {"detail": "This account has been deactivated."},
                status=status.HTTP_403_FORBIDDEN,
            )

        # Two-factor check
        if user.two_factor_enabled and user.two_factor_secret:
            if not otp_code:
                return Response(
                    {
                        "requires_2fa": True,
                        "detail": "Two-factor authentication code required.",
                    },
                    status=status.HTTP_200_OK,
                )
            totp = pyotp.TOTP(user.two_factor_secret)
            if not totp.verify(otp_code, valid_window=1):
                LoginHistory.objects.create(
                    user=user,
                    email_attempted=email,
                    success=False,
                    failure_reason="Invalid 2FA code",
                    ip_address=ip,
                    user_agent=ua[:512],
                    device_info=device_name,
                )
                return Response(
                    {"detail": "Invalid two-factor authentication code."},
                    status=status.HTTP_401_UNAUTHORIZED,
                )

        # Reset lockout & record successful login
        user.failed_login_attempts = 0
        user.locked_until = None
        user.last_login_ip = ip
        user.last_login = timezone.now()
        user.save(update_fields=["failed_login_attempts", "locked_until", "last_login_ip", "last_login"])

        UserPreference.objects.get_or_create(user=user)
        django_login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        refresh = RefreshToken.for_user(user)

        session = UserSession.objects.create(
            user=user,
            session_token=secrets.token_urlsafe(32),
            device_name=device_name,
            browser=browser,
            os_name=os_name,
            ip_address=ip,
            user_agent=ua[:512],
            expires_at=timezone.now() + timedelta(days=7),
        )
        LoginHistory.objects.create(
            user=user,
            email_attempted=email,
            success=True,
            ip_address=ip,
            user_agent=ua[:512],
            device_info=device_name,
        )
        record_audit_log(
            action="login",
            resource_type="Auth",
            resource_id=user.id,
            resource_name=user.email,
            user=user,
            company=user.company,
            request=request,
        )

        return Response(
            {
                "user": UserSerializer(user).data,
                "tokens": {
                    "access": str(refresh.access_token),
                    "refresh": str(refresh),
                },
                "session_id": str(session.id),
            },
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        refresh_token = request.data.get("refresh")
        if refresh_token:
            try:
                token = RefreshToken(refresh_token)
                token.blacklist()
            except Exception:
                pass

        session_id = request.data.get("session_id")
        if session_id:
            UserSession.objects.filter(id=session_id, user=request.user).update(is_active=False)

        record_audit_log(
            action="logout",
            resource_type="Auth",
            resource_id=request.user.id,
            resource_name=request.user.email,
            user=request.user,
            company=request.user.company,
            request=request,
        )
        django_logout(request)
        return Response({"detail": "Logged out successfully."})


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        UserPreference.objects.get_or_create(user=request.user)
        return Response(UserSerializer(request.user).data)

    def patch(self, request):
        allowed = {"first_name", "last_name", "phone", "job_title", "avatar"}
        data = {k: v for k, v in request.data.items() if k in allowed}
        serializer = UserSerializer(request.user, data=data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class UserPreferenceView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        pref, _ = UserPreference.objects.get_or_create(user=request.user)
        return Response(UserPreferenceSerializer(pref).data)

    def patch(self, request):
        pref, _ = UserPreference.objects.get_or_create(user=request.user)
        serializer = UserPreferenceSerializer(pref, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = request.user
        if not user.check_password(serializer.validated_data["current_password"]):
            return Response(
                {"detail": "Current password is incorrect."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user.set_password(serializer.validated_data["new_password"])
        user.save()
        record_audit_log(
            action="update",
            resource_type="Password",
            resource_id=user.id,
            resource_name=user.email,
            user=user,
            company=user.company,
            request=request,
        )
        return Response({"detail": "Password changed successfully."})


class ForgotPasswordView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    def post(self, request):
        serializer = ForgotPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].lower()
        user = User.objects.filter(email__iexact=email, is_active=True).first()
        token_val = None
        if user:
            reset_token = PasswordResetToken.create_for_user(user)
            token_val = reset_token.token
            reset_url = f"{settings.FRONTEND_URL}/login.html?reset_token={reset_token.token}"
            send_mail(
                subject="Meridian CRM — Password Reset Instructions",
                message=f"Reset your password using this token (expires in 1 hour): {reset_token.token}\nLink: {reset_url}",
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                fail_silently=True,
            )
        resp = {
            "detail": "If an account with that email exists, password reset instructions have been sent."
        }
        # In DEBUG/testing console mode, never leak tokens in production!
        if settings.DEBUG and token_val:
            resp["debug_reset_token"] = token_val
        return Response(resp)


class ResetPasswordView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    def post(self, request):
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        token_obj = PasswordResetToken.objects.filter(
            token=serializer.validated_data["token"]
        ).select_related("user").first()

        if not token_obj or not token_obj.is_valid:
            return Response(
                {"detail": "Password reset token is invalid or has expired."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = token_obj.user
        user.set_password(serializer.validated_data["new_password"])
        user.failed_login_attempts = 0
        user.locked_until = None
        user.save()
        token_obj.used_at = timezone.now()
        token_obj.save(update_fields=["used_at"])
        return Response({"detail": "Password has been reset successfully. You may now log in."})


class VerifyEmailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        token = request.query_params.get("token", "")
        return self._verify(token)

    def post(self, request):
        token = request.data.get("token", "")
        return self._verify(token)

    def _verify(self, token):
        vtoken = EmailVerificationToken.objects.filter(token=token).select_related("user").first()
        if not vtoken or not vtoken.is_valid:
            return Response(
                {"detail": "Verification token is invalid or expired."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        vtoken.user.is_email_verified = True
        vtoken.user.save(update_fields=["is_email_verified"])
        vtoken.used_at = timezone.now()
        vtoken.save(update_fields=["used_at"])
        return Response({"detail": "Email verified successfully."})


class TwoFactorView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        action_type = request.data.get("action", "setup")
        user = request.user

        if action_type == "setup":
            secret = pyotp.random_base32()
            user.two_factor_secret = secret
            user.save(update_fields=["two_factor_secret"])
            uri = pyotp.TOTP(secret).provisioning_uri(
                name=user.email, issuer_name="Meridian CRM"
            )
            return Response({"secret": secret, "provisioning_uri": uri})

        elif action_type == "enable":
            code = (request.data.get("code") or "").strip()
            if not user.two_factor_secret:
                return Response({"detail": "Initialize 2FA setup first."}, status=400)
            if not pyotp.TOTP(user.two_factor_secret).verify(code, valid_window=1):
                return Response({"detail": "Invalid verification code."}, status=400)
            user.two_factor_enabled = True
            user.save(update_fields=["two_factor_enabled"])
            return Response({"detail": "Two-factor authentication enabled.", "two_factor_enabled": True})

        elif action_type == "disable":
            password = request.data.get("password", "")
            if not user.check_password(password):
                return Response({"detail": "Invalid password."}, status=400)
            user.two_factor_enabled = False
            user.two_factor_secret = ""
            user.save(update_fields=["two_factor_enabled", "two_factor_secret"])
            return Response({"detail": "Two-factor authentication disabled.", "two_factor_enabled": False})

        return Response({"detail": "Unsupported action."}, status=400)


class SessionsAndHistoryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        sessions = UserSession.objects.filter(user=request.user, is_active=True)[:20]
        history = LoginHistory.objects.filter(user=request.user)[:30]
        return Response(
            {
                "sessions": UserSessionSerializer(sessions, many=True).data,
                "login_history": LoginHistorySerializer(history, many=True).data,
            }
        )

    def delete(self, request):
        session_id = request.query_params.get("session_id")
        if session_id:
            UserSession.objects.filter(id=session_id, user=request.user).update(is_active=False)
            return Response({"detail": "Session revoked."})
        UserSession.objects.filter(user=request.user, is_active=True).update(is_active=False)
        return Response({"detail": "All active sessions revoked."})


class UserViewSet(viewsets.ModelViewSet):
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated, HasModulePermission]
    permission_module = "users"
    filterset_fields = ["role_slug", "branch", "department", "is_active"]
    search_fields = ["email", "first_name", "last_name", "job_title", "phone"]
    ordering_fields = ["first_name", "email", "date_joined", "last_login"]

    def get_queryset(self):
        user = self.request.user
        qs = User.objects.select_related("company", "branch", "department", "role").all()
        if user.is_superuser or user.role_slug == "super_admin":
            company_id = self.request.query_params.get("company_id")
            if company_id:
                return qs.filter(company_id=company_id)
            if user.company_id:
                return qs.filter(company_id=user.company_id)
            return qs
        if not user.company_id:
            return qs.none()
        qs = qs.filter(company_id=user.company_id)
        if user.is_branch_restricted and user.branch_id:
            qs = qs.filter(branch_id=user.branch_id)
        return qs

    def perform_create(self, serializer):
        role_slug = serializer.validated_data.get("role_slug", "employee")
        if role_slug == "super_admin" and not (
            self.request.user.is_superuser or self.request.user.role_slug == "super_admin"
        ):
            raise PermissionDenied("Only Super Administrators can assign the Super Administrator role.")

        role_obj = serializer.validated_data.get("role")
        if not role_obj:
            ensure_system_permissions_and_roles()
            role_obj = Role.objects.filter(slug=role_slug).first()

        user = serializer.save(
            company=self.request.user.company,
            role=role_obj,
        )
        record_audit_log(
            action="create",
            resource_type="User",
            resource_id=user.id,
            resource_name=user.email,
            user=self.request.user,
            company=self.request.user.company,
            request=self.request,
        )

    def perform_update(self, serializer):
        role_slug = serializer.validated_data.get("role_slug")
        if role_slug == "super_admin" and not (
            self.request.user.is_superuser or self.request.user.role_slug == "super_admin"
        ):
            raise PermissionDenied("Only Super Administrators can assign the Super Administrator role.")
        extra = {}
        if role_slug and not serializer.validated_data.get("role"):
            role_obj = Role.objects.filter(slug=role_slug).first()
            if role_obj:
                extra["role"] = role_obj
        user = serializer.save(**extra)
        record_audit_log(
            action="permission_change" if role_slug else "update",
            resource_type="User",
            resource_id=user.id,
            resource_name=user.email,
            user=self.request.user,
            company=self.request.user.company,
            request=self.request,
        )


class RoleViewSet(viewsets.ModelViewSet):
    serializer_class = RoleSerializer
    permission_classes = [IsAuthenticated, HasModulePermission]
    permission_module = "users"

    def get_queryset(self):
        ensure_system_permissions_and_roles()
        company = self.request.user.company
        if company:
            return Role.objects.filter(company__in=[None, company]).prefetch_related("permissions")
        return Role.objects.filter(company__isnull=True).prefetch_related("permissions")

    def perform_create(self, serializer):
        serializer.save(company=self.request.user.company, is_system=False)

    @action(detail=False, methods=["get"], url_path="permissions")
    def all_permissions(self, request):
        ensure_system_permissions_and_roles()
        perms = CRMPermission.objects.all()
        return Response(CRMPermissionSerializer(perms, many=True).data)
