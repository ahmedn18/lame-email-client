import imaplib
import smtplib
import socket
import ssl


def describe_error(error: Exception) -> str:
    if isinstance(error, smtplib.SMTPAuthenticationError):
        return "SMTP authentication failed. Check your email and password."
    if isinstance(error, smtplib.SMTPConnectError):
        return "Could not connect to the SMTP server. Verify SMTP host and port."
    if isinstance(error, smtplib.SMTPRecipientsRefused):
        return "Recipient address was refused by the SMTP server."
    if isinstance(error, smtplib.SMTPServerDisconnected):
        return "SMTP server disconnected unexpectedly."
    if isinstance(error, imaplib.IMAP4.error):
        return "IMAP request failed. Check credentials and mailbox permissions."
    if isinstance(error, socket.gaierror):
        return "Server hostname could not be resolved. Verify IMAP/SMTP host names."
    if isinstance(error, socket.timeout):
        return "Connection timed out while talking to the mail server."
    if isinstance(error, ssl.SSLError):
        return "TLS/SSL negotiation failed with the mail server."

    return str(error) if str(error) else error.__class__.__name__


def format_action_error(action: str, error: Exception) -> str:
    return f"Failed to {action}: {describe_error(error)}"
