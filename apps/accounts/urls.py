from django.urls import path

from apps.accounts.api.views.invitation_views import InvitationAcceptView, InvitationValidateView
from apps.accounts.api.views.password_views import (
    PasswordChangeView,
    PasswordResetConfirmView,
    PasswordResetRequestView,
    PasswordResetValidateView,
)
from apps.accounts.api.views.session_views import LoginView, LogoutView, MeView, RefreshView

app_name = "accounts"

urlpatterns = [
    path("login/", LoginView.as_view(), name="login"),
    path("token/refresh/", RefreshView.as_view(), name="token-refresh"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("me/", MeView.as_view(), name="me"),
    path("password/change/", PasswordChangeView.as_view(), name="password-change"),
    path("password-reset/", PasswordResetRequestView.as_view(), name="password-reset"),
    path(
        "password-reset/validate/",
        PasswordResetValidateView.as_view(),
        name="password-reset-validate",
    ),
    path(
        "password-reset/confirm/",
        PasswordResetConfirmView.as_view(),
        name="password-reset-confirm",
    ),
    path("invitations/validate/", InvitationValidateView.as_view(), name="invitation-validate"),
    path("invitations/accept/", InvitationAcceptView.as_view(), name="invitation-accept"),
]
