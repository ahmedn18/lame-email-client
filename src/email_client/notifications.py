from __future__ import annotations


def _compact_message(message: str, max_length: int = 180) -> str:
    compact = " ".join(message.split())
    if not compact:
        return "You have a new email."
    if len(compact) <= max_length:
        return compact
    return compact[: max_length - 3].rstrip() + "..."


def send_push_notification(title: str, message: str, timeout: int = 6) -> bool:
    try:
        from plyer import notification
    except ImportError:
        return False

    notification_title = title.strip() if title.strip() else "Email Client"
    notification_message = _compact_message(message)

    try:
        notification.notify(
            title=notification_title,
            message=notification_message,
            app_name="Email Client",
            timeout=timeout,
        )
    except (RuntimeError, OSError, ValueError, TypeError):
        return False

    return True
