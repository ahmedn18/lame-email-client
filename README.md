# Email Client App (SMTP + IMAP)

[![CI](https://github.com/ahmedn18/lame-email-client/actions/workflows/ci.yml/badge.svg)](https://github.com/ahmedn18/lame-email-client/actions/workflows/ci.yml)

This project implements a simple email client in Python:

- `email-client-send` sends emails using `smtplib` (SMTP).
- `email-client-receive` fetches the latest email body using `imaplib` (IMAP).

## Project Structure

- `src/email_client/`: package source code.
- `src/email_client/config.py`: loads `.env` values and validates required configuration.
- `src/email_client/errors.py`: consistent, human-readable error formatting.
- `src/email_client/sender.py`: SMTP send flow and CLI entrypoint.
- `src/email_client/receiver.py`: IMAP latest-email fetch flow and CLI entrypoint.
- `src/email_client/poll_receiver.py`: IMAP poller with desktop notifications.
- `src/email_client/gui.py`: Tkinter GUI entrypoint.
- Root `sender.py`, `receiver.py`, `poll_receiver.py`, `gui.py`: backward-compatible wrappers.
- `pyproject.toml`: packaging metadata and console-script entrypoints.

## Setup

### Install directly from GitHub

```bash
pip install git+https://github.com/ahmedn18/lame-email-client.git
```

For desktop notifications, also install:

```bash
pip install plyer
```

### Local development setup

1. Copy `.env.example` to `.env`.
2. Fill in real credentials and server settings.
3. Install in editable mode:

```bash
cp .env.example .env
pip install -e ".[notifications]"
```

## Send an Email

```bash
email-client-send --subject "Test Subject" --body "Hello from SMTP"
```

Optional overrides:

```bash
email-client-send \
  --from-email your_sender@example.com \
  --password your_password \
  --to-email your_recipient@example.com \
  --subject "Subject" \
  --body "Body text" \
  --smtp-host smtp.example.com \
  --smtp-port 587
```

## Receive Latest Email

```bash
email-client-receive
```

`receiver` resolves mailbox credentials in this order:
- CLI flags (`--email`, `--password`)
- `RECIPIENT_EMAIL` / `RECIPIENT_PASSWORD`
- fallback: `SENDER_EMAIL` / `SENDER_PASSWORD`

For host convenience, if `IMAP_HOST` does not start with `imap.`, it also tries `imap.<IMAP_HOST>` automatically.

Note: `mail.tm` is API-only (not IMAP/SMTP). Use a provider that exposes real IMAP/SMTP endpoints.

Optional overrides:

```bash
email-client-receive \
  --email your_mailbox@example.com \
  --password your_password \
  --imap-host imap.example.com \
  --imap-port 993
```

## Push Notifications Poller (plyer)

If you want continuous notifications, run the polling script:

```bash
email-client-poll --interval 15
```

This checks the inbox every 15 seconds and sends a desktop notification only when a **new** latest email appears.

Useful options:

```bash
email-client-poll --notify-existing
```

`--notify-existing` sends one notification for the current latest email on startup.

## GUI App (Tkinter)

You can run a beginner-friendly GUI with both modes:
- **Send email**
- **Receive latest email**

```bash
email-client-gui
```

The GUI lets you enter:
- sender/mailbox email
- password
- receiver email (send mode)
- subject + body (send mode)
- SMTP and IMAP host/port

Mode behavior:
- **Send mode** uses SMTP settings and sends an email.
- **Receive mode** uses IMAP settings and fetches the latest email body.

## Error Handling

Both scripts catch configuration and network/protocol errors and print friendly messages instead of raw tracebacks.

## Backward Compatibility

The old root-level commands still work:

```bash
python3 sender.py
python3 receiver.py
python3 poll_receiver.py
python3 gui.py
```
