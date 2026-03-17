from __future__ import annotations

# for command line arguemnts
import argparse
# Import smtplib for the actual sending function
import smtplib
# Import the email modules we'll need
from email.message import EmailMessage

from .config import ConfigError, SMTPSettings, load_env_file, resolve_port, resolve_required
from .errors import format_action_error

#
# import smtplib
#
# from email.message import EmailMessage
#
# # Open the plain text file whose name is in textfile for reading.
# with open(textfile) as fp:
#     # Create a text/plain message
#     msg = EmailMessage()
#     msg.set_content(fp.read())
#
# # me == the sender's email address
# # you == the recipient's email address
# msg['Subject'] = f'The contents of {textfile}'
# msg['From'] = me
# msg['To'] = you
#
# # Send the message via our own SMTP server.
# s = smtplib.SMTP('localhost')
# s.send_message(msg)
# s.quit()
#

def _validate_subject(subject: str) -> boolean:
    if not subject.strip():
        raise ValueError("Email subject cannot be empty.")

def _validate_body(body: str) -> boolean:
    if not body.strip():
        raise ValueError("Email body cannot be empty.")

def send_email(
    sender_email: str,
    password: str,
    recipient_email: str,
    subject: str,
    body: str,
    smtp: SMTPSettings,
) -> None:

    message = EmailMessage()
    message.set_content(body)
    message["From"] = sender_email
    message["To"] = recipient_email
    message["Subject"] = subject

    with smtplib.SMTP(smtp.host, smtp.port, timeout=30) as client:
        client.ehlo() # server responds with its features
        client.starttls() # perform a TLS handshake
        client.ehlo() # after establishing a TLS connection, the server forgets the first EHLO command, so we must introduce ourselves again
        client.login(sender_email, password)
        client.send_message(message)


def _required_cli_text(value: str | None, label: str, flag: str) -> str:
    if value is None or not value.strip():
        raise ConfigError(f"{label} is required. Pass it with {flag}.")
    return value.strip()


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Send an email via SMTP.")
    parser.add_argument("--from-email", dest="from_email", help="Sender email address")
    parser.add_argument("--password", help="Sender account password")
    parser.add_argument("--to-email", dest="to_email", help="Recipient email address")
    parser.add_argument("--subject", help="Email subject")
    parser.add_argument("--body", help="Email body")
    parser.add_argument("--smtp-host", dest="smtp_host", help="SMTP server hostname")
    parser.add_argument("--smtp-port", dest="smtp_port", type=int, help="SMTP server port")
    return parser


def main(argv: list[str] | None = None) -> int:
    load_env_file()
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        from_email = resolve_required(args.from_email, "SENDER_EMAIL", "Sender email")
        password = resolve_required(args.password, "SENDER_PASSWORD", "Sender password")
        to_email = resolve_required(args.to_email, "RECIPIENT_EMAIL", "Recipient email")
        subject = _required_cli_text(args.subject, "Email subject", "--subject")
        body = _required_cli_text(args.body, "Email body", "--body")
        smtp_host = resolve_required(args.smtp_host, "SMTP_HOST", "SMTP host")
        smtp_port = resolve_port(args.smtp_port, "SMTP_PORT", "SMTP port")

        send_email(
            sender_email=from_email,
            password=password,
            recipient_email=to_email,
            subject=subject,
            body=body,
            smtp=SMTPSettings(host=smtp_host, port=smtp_port),
        )
    except (ConfigError, ValueError) as error:
        print(f"Configuration error: {error}")
        return 1
    except (smtplib.SMTPException, OSError) as error:
        print(format_action_error("send email", error))
        return 1

    print("Email sent successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
