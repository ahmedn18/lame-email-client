from __future__ import annotations

import argparse
import imaplib
import os
from dataclasses import dataclass
from email import message_from_bytes, policy
from email.message import Message

from .config import ConfigError, IMAPSettings, load_env_file, resolve_port, resolve_required
from .errors import format_action_error


@dataclass(frozen=True)
class LatestEmail:
    message_id: str
    body: str


def _decode_part_text(part: Message) -> str:
    # Try to decode the email message using the `email` library
    try:
        content = part.get_content()
        if isinstance(content, str):
            return content.strip()
    except (LookupError, ValueError):
        pass
        
    # get the raw bytes of the message and decode it
    payload = part.get_payload(decode=True)
    if payload is None:
        return ""
    # ask the `email` library about what encoding scheme is used in the email message, otherwise, use utf-8.
    charset = part.get_content_charset() or "utf-8"
    try:
        return payload.decode(charset, errors="replace").strip()
    except LookupError:
        return payload.decode("utf-8", errors="replace").strip()


def _extract_body(message: Message) -> str:
    if not message.is_multipart():
        return _decode_part_text(message)

    for part in message.walk():
        disposition = (part.get("Content-Disposition") or "").lower()
        if "attachment" in disposition:
            continue
        if part.get_content_type() == "text/plain":
            text = _decode_part_text(part)
            if text:
                return text

    for part in message.walk():
        disposition = (part.get("Content-Disposition") or "").lower()
        if "attachment" in disposition:
            continue
        if part.get_content_type() == "text/html":
            text = _decode_part_text(part)
            if text:
                return text

    return ""


def fetch_latest_email(
    email_address: str,
    password: str,
    imap: IMAPSettings,
) -> LatestEmail | None:
    host_candidates = [imap.host]
    if imap.host and not imap.host.lower().startswith("imap."):
        host_candidates.append(f"imap.{imap.host}")

    last_connect_error: OSError | None = None
    for host in host_candidates:
        try:
            with imaplib.IMAP4_SSL(host, imap.port, timeout=30) as mailbox:
                mailbox.login(email_address, password)

                select_status, _ = mailbox.select("INBOX")
                if select_status != "OK":
                    raise RuntimeError("Unable to open INBOX.")

                search_status, search_data = mailbox.search(None, "ALL")
                if search_status != "OK":
                    raise RuntimeError("Unable to search INBOX.")

                message_ids = search_data[0].split() if search_data and search_data[0] else []
                if not message_ids:
                    return None
                
                # extract the last email 
                latest_id = message_ids[-1]
                fetch_status, fetch_data = mailbox.fetch(latest_id, "(RFC822)")
                if fetch_status != "OK":
                    raise RuntimeError("Unable to fetch latest email.")

                raw_message = None
                for item in fetch_data:
                    if isinstance(item, tuple) and len(item) >= 2:
                        raw_message = item[1]
                        break

                if raw_message is None:
                    raise RuntimeError("Server returned an empty email payload.")

                message = message_from_bytes(raw_message, policy=policy.default)
                return LatestEmail(
                    message_id=latest_id.decode("ascii", errors="replace").strip(),
                    body=_extract_body(message),
                )
        except OSError as error:
            last_connect_error = error
            continue

    tried_hosts = ", ".join(host_candidates)
    raise RuntimeError(
        f"Unable to connect to IMAP server (tried: {tried_hosts}) with port {imap.port}."
    ) from last_connect_error


def fetch_latest_email_body(
    email_address: str,
    password: str,
    imap: IMAPSettings,
) -> str | None:
    latest = fetch_latest_email(email_address=email_address, password=password, imap=imap)
    return None if latest is None else latest.body


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Fetch the latest email body via IMAP.")
    parser.add_argument("--email", help="Mailbox email address")
    parser.add_argument("--password", help="Mailbox password")
    parser.add_argument("--imap-host", dest="imap_host", help="IMAP server hostname")
    parser.add_argument("--imap-port", dest="imap_port", type=int, help="IMAP server port")
    return parser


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

        body = fetch_latest_email_body(
            email_address=email_address,
            password=password,
            imap=IMAPSettings(host=imap_host, port=imap_port),
        )
    except ConfigError as error:
        print(f"Configuration error: {error}")
        return 1
    except (RuntimeError, imaplib.IMAP4.error, OSError) as error:
        print(format_action_error("receive email", error))
        return 1

    if body is None:
        print("Inbox is empty.")
    elif body:
        print(body)
    else:
        print("(Latest email has no readable text body.)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
