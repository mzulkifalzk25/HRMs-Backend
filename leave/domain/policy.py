"""Leave policy values in one place (D-060, D-088, D-089; provisional D-090). Port of
`lib/leave-policy.ts`. Change a rule here, not in services."""

REASON_MIN_LENGTH = 5
ALLOW_NEGATIVE_BALANCE = False
ALLOW_OVERLAP = False
CANCEL_APPROVED_UNTIL_DAY_BEFORE_START = True

ATTACHMENT_CONTENT_TYPES = ("application/pdf", "image/jpeg", "image/png")
ATTACHMENT_EXTENSIONS = (".pdf", ".jpg", ".jpeg", ".png")
ATTACHMENT_MAX_BYTES = 5 * 1024 * 1024

# Magic numbers: the content type is sniffed, never trusted from the client.
_SIGNATURES = (
    (b"%PDF-", "application/pdf"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
)


def sniff_content_type(head: bytes) -> str | None:
    for signature, content_type in _SIGNATURES:
        if head.startswith(signature):
            return content_type
    return None


def leave_year_of(day) -> int:
    """Calendar leave year (provisional D-090, Q-LEAVE-01)."""
    return day.year


def days_label(days: int) -> str:
    return f"{days} {'day' if days == 1 else 'days'}"
