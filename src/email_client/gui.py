from __future__ import annotations

import imaplib
import os
import smtplib
import tkinter as tk
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText

from .config import ConfigError, IMAPSettings, SMTPSettings, load_env_file, resolve_port, resolve_required
from .errors import format_action_error
from .receiver import fetch_latest_email_body
from .sender import send_email


def _env_default(name: str) -> str:
    value = os.getenv(name)
    return value.strip() if value and value.strip() else ""


def _parse_optional_port(raw_value: str, label: str) -> int | None:
    stripped = raw_value.strip()
    if not stripped:
        return None

    try:
        port = int(stripped)
    except ValueError as exc:
        raise ConfigError(f"{label} must be a valid integer, got {raw_value!r}.") from exc

    if port <= 0:
        raise ConfigError(f"{label} must be a positive integer, got {port}.")
    return port


class EmailClientGUI:
    def __init__(self, root: tk.Tk) -> None:
        load_env_file()

        self.root = root
        self.root.title("Email Client (SMTP + IMAP)")
        self.root.minsize(700, 620)

        self.mode_var = tk.StringVar(value="send")
        self.email_var = tk.StringVar(value=_env_default("SENDER_EMAIL"))
        self.password_var = tk.StringVar(value=_env_default("SENDER_PASSWORD"))
        self.recipient_var = tk.StringVar(value=_env_default("RECIPIENT_EMAIL"))
        self.subject_var = tk.StringVar()
        self.smtp_host_var = tk.StringVar(value=_env_default("SMTP_HOST"))
        self.smtp_port_var = tk.StringVar(value=_env_default("SMTP_PORT"))
        self.imap_host_var = tk.StringVar(value=_env_default("IMAP_HOST"))
        self.imap_port_var = tk.StringVar(value=_env_default("IMAP_PORT"))

        self._build_ui()
        self._on_mode_change()

    def _build_ui(self) -> None:
        container = ttk.Frame(self.root, padding=12)
        container.grid(row=0, column=0, sticky="nsew")

        self.root.grid_rowconfigure(0, weight=1)
        self.root.grid_columnconfigure(0, weight=1)
        container.grid_columnconfigure(1, weight=1)

        row = 0
        ttk.Label(container, text="Mode").grid(row=row, column=0, sticky="w", pady=(0, 8))
        mode_frame = ttk.Frame(container)
        mode_frame.grid(row=row, column=1, sticky="w", pady=(0, 8))
        ttk.Radiobutton(
            mode_frame,
            text="Send email",
            value="send",
            variable=self.mode_var,
            command=self._on_mode_change,
        ).grid(row=0, column=0, padx=(0, 8))
        ttk.Radiobutton(
            mode_frame,
            text="Receive latest email",
            value="receive",
            variable=self.mode_var,
            command=self._on_mode_change,
        ).grid(row=0, column=1)

        row += 1
        ttk.Label(container, text="Sender / Mailbox Email").grid(row=row, column=0, sticky="w", pady=4)
        self.email_entry = ttk.Entry(container, textvariable=self.email_var)
        self.email_entry.grid(row=row, column=1, sticky="ew", pady=4)

        row += 1
        ttk.Label(container, text="Password").grid(row=row, column=0, sticky="w", pady=4)
        self.password_entry = ttk.Entry(container, textvariable=self.password_var, show="*")
        self.password_entry.grid(row=row, column=1, sticky="ew", pady=4)

        row += 1
        ttk.Label(container, text="Receiver Email").grid(row=row, column=0, sticky="w", pady=4)
        self.recipient_entry = ttk.Entry(container, textvariable=self.recipient_var)
        self.recipient_entry.grid(row=row, column=1, sticky="ew", pady=4)

        row += 1
        ttk.Label(container, text="Subject").grid(row=row, column=0, sticky="w", pady=4)
        self.subject_entry = ttk.Entry(container, textvariable=self.subject_var)
        self.subject_entry.grid(row=row, column=1, sticky="ew", pady=4)

        row += 1
        ttk.Label(container, text="Body").grid(row=row, column=0, sticky="nw", pady=4)
        self.body_text = ScrolledText(container, height=9, wrap="word")
        self.body_text.grid(row=row, column=1, sticky="nsew", pady=4)
        container.grid_rowconfigure(row, weight=1)

        row += 1
        ttk.Separator(container, orient="horizontal").grid(row=row, column=0, columnspan=2, sticky="ew", pady=10)

        row += 1
        ttk.Label(container, text="SMTP Host").grid(row=row, column=0, sticky="w", pady=4)
        self.smtp_host_entry = ttk.Entry(container, textvariable=self.smtp_host_var)
        self.smtp_host_entry.grid(row=row, column=1, sticky="ew", pady=4)

        row += 1
        ttk.Label(container, text="SMTP Port").grid(row=row, column=0, sticky="w", pady=4)
        self.smtp_port_entry = ttk.Entry(container, textvariable=self.smtp_port_var)
        self.smtp_port_entry.grid(row=row, column=1, sticky="ew", pady=4)

        row += 1
        ttk.Label(container, text="IMAP Host").grid(row=row, column=0, sticky="w", pady=4)
        self.imap_host_entry = ttk.Entry(container, textvariable=self.imap_host_var)
        self.imap_host_entry.grid(row=row, column=1, sticky="ew", pady=4)

        row += 1
        ttk.Label(container, text="IMAP Port").grid(row=row, column=0, sticky="w", pady=4)
        self.imap_port_entry = ttk.Entry(container, textvariable=self.imap_port_var)
        self.imap_port_entry.grid(row=row, column=1, sticky="ew", pady=4)

        row += 1
        self.action_button = ttk.Button(container, text="Send Email", command=self._run_action)
        self.action_button.grid(row=row, column=0, columnspan=2, sticky="ew", pady=(12, 8))

        row += 1
        ttk.Label(container, text="Output").grid(row=row, column=0, sticky="nw", pady=4)
        self.output_text = ScrolledText(container, height=8, wrap="word")
        self.output_text.grid(row=row, column=1, sticky="nsew", pady=4)
        self.output_text.configure(state="disabled")

    def _set_output(self, text: str) -> None:
        self.output_text.configure(state="normal")
        self.output_text.delete("1.0", "end")
        self.output_text.insert("1.0", text)
        self.output_text.configure(state="disabled")

    @staticmethod
    def _set_entry_state(entry: ttk.Entry, enabled: bool) -> None:
        entry.configure(state="normal" if enabled else "disabled")

    def _set_text_state(self, enabled: bool) -> None:
        self.body_text.configure(state="normal" if enabled else "disabled")
        if not enabled:
            self.body_text.delete("1.0", "end")

    def _on_mode_change(self) -> None:
        sending = self.mode_var.get() == "send"
        self.action_button.configure(text="Send Email" if sending else "Receive Latest Email")

        self._set_entry_state(self.recipient_entry, sending)
        self._set_entry_state(self.subject_entry, sending)
        self._set_text_state(sending)
        self._set_entry_state(self.smtp_host_entry, sending)
        self._set_entry_state(self.smtp_port_entry, sending)
        self._set_entry_state(self.imap_host_entry, not sending)
        self._set_entry_state(self.imap_port_entry, not sending)

    @staticmethod
    def _resolve_mailbox_value(
        raw_value: str,
        primary_env: str,
        fallback_env: str,
        label: str,
    ) -> str:
        if raw_value.strip():
            return raw_value.strip()

        primary_value = os.getenv(primary_env)
        if primary_value is not None and primary_value.strip():
            return primary_value.strip()

        return resolve_required(None, fallback_env, label)

    def _run_action(self) -> None:
        if self.mode_var.get() == "send":
            self._send_email_action()
        else:
            self._receive_email_action()

    def _send_email_action(self) -> None:
        try:
            sender_email = resolve_required(self.email_var.get(), "SENDER_EMAIL", "Sender email")
            password = resolve_required(self.password_var.get(), "SENDER_PASSWORD", "Sender password")
            recipient_email = resolve_required(self.recipient_var.get(), "RECIPIENT_EMAIL", "Recipient email")

            subject = self.subject_var.get().strip()
            if not subject:
                raise ConfigError("Email subject is required.")

            body = self.body_text.get("1.0", "end").strip()
            if not body:
                raise ConfigError("Email body is required.")

            smtp_host = resolve_required(self.smtp_host_var.get(), "SMTP_HOST", "SMTP host")
            smtp_port = resolve_port(
                _parse_optional_port(self.smtp_port_var.get(), "SMTP port"),
                "SMTP_PORT",
                "SMTP port",
            )

            send_email(
                sender_email=sender_email,
                password=password,
                recipient_email=recipient_email,
                subject=subject,
                body=body,
                smtp=SMTPSettings(host=smtp_host, port=smtp_port),
            )
        except (ConfigError, ValueError) as error:
            self._set_output(f"Configuration error: {error}")
            return
        except (smtplib.SMTPException, OSError) as error:
            self._set_output(format_action_error("send email", error))
            return

        self._set_output("Email sent successfully.")

    def _receive_email_action(self) -> None:
        try:
            mailbox_email = self._resolve_mailbox_value(
                raw_value=self.email_var.get(),
                primary_env="RECIPIENT_EMAIL",
                fallback_env="SENDER_EMAIL",
                label="Mailbox email",
            )
            mailbox_password = self._resolve_mailbox_value(
                raw_value=self.password_var.get(),
                primary_env="RECIPIENT_PASSWORD",
                fallback_env="SENDER_PASSWORD",
                label="Mailbox password",
            )
            imap_host = resolve_required(self.imap_host_var.get(), "IMAP_HOST", "IMAP host")
            imap_port = resolve_port(
                _parse_optional_port(self.imap_port_var.get(), "IMAP port"),
                "IMAP_PORT",
                "IMAP port",
            )

            body = fetch_latest_email_body(
                email_address=mailbox_email,
                password=mailbox_password,
                imap=IMAPSettings(host=imap_host, port=imap_port),
            )
        except ConfigError as error:
            self._set_output(f"Configuration error: {error}")
            return
        except (RuntimeError, imaplib.IMAP4.error, OSError) as error:
            self._set_output(format_action_error("receive email", error))
            return

        if body is None:
            self._set_output("Inbox is empty.")
        elif body:
            self._set_output(body)
        else:
            self._set_output("(Latest email has no readable text body.)")


def main() -> int:
    root = tk.Tk()
    EmailClientGUI(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
