from django.db import transaction
from django.utils import timezone

from apps.accounts.domain.services.invitations import activate_invited_user
from apps.accounts.domain.services.passwords import set_new_password
from apps.accounts.domain.services.tokens import consume_token
from apps.accounts.models import InvitationToken
from apps.accounts.queries import find_token, require_usable_token


class AcceptInvitationUseCase:
    """The invited person sets a first password; the account becomes active."""

    @transaction.atomic
    def execute(self, raw_token: str, password: str) -> None:
        token = require_usable_token(
            find_token(InvitationToken, raw_token, for_update=True), timezone.now()
        )
        set_new_password(token.user, password)
        activate_invited_user(token.user)
        consume_token(token)
