from __future__ import annotations

import argparse
import imaplib
import os
import time

from .config import ConfigError, IMAPSettings, load_env_file, resolve_port, resolve_required
from .errors import format_action_error
from .notifications import send_push_notification
from .receiver import fetch_latest_email


def _resolve_mailbox_value(
    cli_value: str | None,
    primary_env: str,
    fallback_env: str,
    label: str,
) -> str:
    if cli_value is not None and cli_value.strip():
        return cli_value.strip()

    primary_value = os.getenv(primary_env)
    if primary_value is not None and primary_value.strip():
        return primary_value.strip()

    return resolve_required(None, fallback_env, label)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Poll inbox via IMAP and send desktop notifications for new emails."
    )
    parser.add_argument("--email", help="Mailbox email address")
    parser.add_argument("--password", help="Mailbox password")
    parser.add_argument("--imap-host", dest="imap_host", help="IMAP server hostname")
    parser.add_argument("--imap-port", dest="imap_port", type=int, help="IMAP server port")
    parser.add_argument(
        "--interval",
        type=int,
        default=15,
        help="Polling interval in seconds (default: 15).",
    )
    parser.add_argument(
        "--notify-existing",
        action="store_true",
        help="Also notify for the current latest email on startup.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    load_env_file()
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        email_address = _resolve_mailbox_value(
            cli_value=args.email,
            primary_env="RECIPIENT_EMAIL",
            fallback_env="SENDER_EMAIL",
            label="Mailbox email",
        )
        password = _resolve_mailbox_value(
            cli_value=args.password,
            primary_env="RECIPIENT_PASSWORD",
            fallback_env="SENDER_PASSWORD",
            label="Mailbox password",
        )
        imap_host = resolve_required(args.imap_host, "IMAP_HOST", "IMAP host")
        imap_port = resolve_port(args.imap_port, "IMAP_PORT", "IMAP port")
    except ConfigError as error:
        print(f"Configuration error: {error}")
        return 1

    interval = args.interval
    if interval <= 0:
        print("Configuration error: Polling interval must be a positive integer.")
        return 1

    imap = IMAPSettings(host=imap_host, port=imap_port)
    last_seen_id: str | None = None

    print(f"Polling inbox every {interval} seconds. Press Ctrl+C to stop.")
    try:
        while True:
            try:
                latest = fetch_latest_email(
                    email_address=email_address,
                    password=password,
                    imap=imap,
                )
            except (RuntimeError, imaplib.IMAP4.error, OSError) as error:
                print(format_action_error("poll inbox", error))
                time.sleep(interval)
                continue

            if latest is not None:
                should_notify = False
                if last_seen_id is None:
                    last_seen_id = latest.message_id
                    should_notify = args.notify_existing
                elif latest.message_id != last_seen_id:
                    last_seen_id = latest.message_id
                    should_notify = True

                if should_notify:
                    body = latest.body if latest.body else "(Latest email has no readable text body.)"
                    notified = send_push_notification("New email received", body)
                    if notified:
                        print(f"New email detected (id: {latest.message_id}). Notification sent.")
                    else:
                        print("Push notification unavailable. Install `plyer` and enable OS notifications.")

            time.sleep(interval)
    except KeyboardInterrupt:
        print("\nStopped polling.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
