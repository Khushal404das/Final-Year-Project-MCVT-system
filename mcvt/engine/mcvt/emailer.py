"""Email delivery of journey videos over SMTP (FR-ED-01 .. FR-ED-04).

Credentials are read from the environment (SMTP_USER / SMTP_PASSWORD, usually
via the .env file) - never from source code (NFR-S-01).
"""

from __future__ import annotations

import logging
import mimetypes
import os
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path

log = logging.getLogger("email")


class EmailService:
    def __init__(self, host: str, port: int, username: str | None = None, password: str | None = None,
                 security: str = "starttls", sender: str | None = None, timeout: float = 60,
                 max_attachment_mb: float = 25):
        self.host, self.port = host, int(port)
        self.username = username if username is not None else os.environ.get("SMTP_USER", "")
        self.password = password if password is not None else os.environ.get("SMTP_PASSWORD", "")
        self.security = (security or "starttls").lower()
        self.sender = sender or self.username
        self.timeout = timeout
        self.max_bytes = int(float(max_attachment_mb) * 1024 * 1024)
        self.attachment: Path | None = None
        self.last_error: str | None = None
        self.recipient: str | None = None

    @classmethod
    def from_config(cls, cfg) -> "EmailService":
        # .env is read again on every send, so an SMTP account saved with email_setup.py
        # works at once - the engine does not have to be restarted.
        env = {**os.environ, **read_smtp_env(Path(cfg.root) / ".env")}
        return cls(
            host=env.get("SMTP_HOST") or cfg.get("email.host"),
            port=int(env.get("SMTP_PORT") or cfg.get("email.port", 587)),
            username=env.get("SMTP_USER", ""),
            password=env.get("SMTP_PASSWORD", ""),
            security=env.get("SMTP_SECURITY") or cfg.get("email.security", "starttls"),
            sender=env.get("SMTP_SENDER") or cfg.get("email.sender") or None,
            timeout=cfg.get("email.timeout", 60),
            max_attachment_mb=cfg.get("email.max_attachment_mb", 25),
        )

    @property
    def configured(self) -> bool:
        return bool(self.host and self.username and self.password)

    def attachVideo(self, video_file: str | Path) -> bool:
        """Remember the video to attach (FR-ED-01)."""
        p = Path(video_file)
        if not p.is_file():
            self.last_error = f"Video file {p} does not exist"
            log.error(self.last_error)
            self.attachment = None
            return False
        self.attachment = p
        return True

    attach_video = attachVideo

    def sendEmail(self, recipient: str | None = None, subject: str = "MCVT journey video", body: str = "",
                  html: str | None = None, inline_images: list[tuple[str, bytes, str]] | None = None) -> bool:
        """Send the message; returns True on success, False on any failure (FR-ED-02/03/04).

        ``html``: optional styled version shown by mail apps that support it (``body`` stays the
        plain-text version). ``inline_images``: (content id, bytes, subtype) shown in the HTML as cid:id."""
        self.last_error = None
        recipient = recipient or self.recipient
        try:
            if not recipient:
                raise ValueError("No recipient address given")
            if not self.username or not self.password:
                what = "no app password saved for " + self.username if self.username else "no SMTP account"
                self.last_error = (f"Email is not set up: {what}. Run  python engine\\email_setup.py  "
                                   "once to save it.")
                log.error(self.last_error)
                return False
            msg = EmailMessage()
            msg["From"] = self.sender or self.username
            msg["To"] = recipient
            msg["Subject"] = subject
            body = body or "Please find the requested journey video attached."
            attach = self.attachment
            if attach is not None and attach.stat().st_size > self.max_bytes:
                # Mail servers refuse large attachments (Gmail: 25 MB). Send the message anyway and
                # point to the dashboard, where the video can be watched and downloaded.
                body += (f"\n\nThe video ({attach.stat().st_size / 1048576:.1f} MB) is larger than the "
                         f"{self.max_bytes / 1048576:.0f} MB email limit, so it is not attached. Open the "
                         f"MCVT dashboard, Requests tab, to watch or download it.")
                log.warning("Video %s is too large to attach; sending the email without it", attach.name)
                attach = None
            msg.set_content(body)
            if html:
                msg.add_alternative(html, subtype="html")
                html_part = msg.get_payload()[-1]
                for cid, data, subtype in inline_images or []:
                    html_part.add_related(data, maintype="image", subtype=subtype, cid=f"<{cid}>",
                                          disposition="inline", filename=f"{cid}.{subtype}")
            if attach is not None:
                ctype = mimetypes.guess_type(attach.name)[0] or "video/mp4"
                maintype, subtype = ctype.split("/", 1)
                msg.add_attachment(attach.read_bytes(), maintype=maintype, subtype=subtype,
                                   filename=attach.name)
            context = ssl.create_default_context()
            if self.security == "ssl":
                server = smtplib.SMTP_SSL(self.host, self.port, timeout=self.timeout, context=context)
            else:
                server = smtplib.SMTP(self.host, self.port, timeout=self.timeout)
            with server:
                if self.security == "starttls":
                    server.starttls(context=context)
                server.login(self.username, self.password)
                server.send_message(msg)
            log.info("Email with %s sent to %s", attach.name if attach else "no attachment", recipient)
            return True
        except smtplib.SMTPAuthenticationError as exc:
            self.last_error = "SMTP login failed - check SMTP_USER / SMTP_PASSWORD (" + _text(exc) + ")"
        except (smtplib.SMTPException, OSError, ValueError) as exc:
            self.last_error = f"Email could not be sent: {_text(exc)}"
        log.error(self.last_error)
        return False

    send_email = sendEmail


SMTP_KEYS = ("SMTP_HOST", "SMTP_PORT", "SMTP_SECURITY", "SMTP_USER", "SMTP_PASSWORD", "SMTP_SENDER")


def read_smtp_env(path: Path) -> dict[str, str]:
    """SMTP_* values from a .env file (empty values are left out)."""
    out: dict[str, str] = {}
    try:
        lines = Path(path).read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return out
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key, val = key.strip(), val.strip().strip('"').strip("'")
        if key in SMTP_KEYS and val:
            out[key] = val
    return out


def _text(exc: Exception) -> str:
    if isinstance(exc, smtplib.SMTPResponseException):
        err = exc.smtp_error.decode(errors="replace") if isinstance(exc.smtp_error, bytes) else str(exc.smtp_error)
        return f"{exc.smtp_code} {err}"
    return str(exc)
