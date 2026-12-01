from django.urls import include, path

from accounts.api.views.invitation_views import InvitationAcceptView, InvitationValidateView
from accounts.api.views.password_views import (
    PasswordChangeView,
    PasswordResetConfirmView,
    PasswordResetRequestView,
    PasswordResetValidateView,
)
from accounts.api.views.session_views import LoginView, LogoutView, MeView, RefreshView
from accounts.api.views.user_views import (
    UserDeactivateView,
    UserDetailView,
    UserListCreateView,
    UserResendInvitationView,
)

app_name = "accounts"

auth_patterns = [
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

user_patterns = [
    path("", UserListCreateView.as_view(), name="users"),
    path("<uuid:user_id>/", UserDetailView.as_view(), name="user-detail"),
    path("<uuid:user_id>/deactivate/", UserDeactivateView.as_view(), name="user-deactivate"),
    path(
        "<uuid:user_id>/resend-invitation/",
        UserResendInvitationView.as_view(),
        name="user-resend-invitation",
    ),
]

urlpatterns = [
    path("auth/", include(auth_patterns)),
    path("users/", include(user_patterns)),
]
