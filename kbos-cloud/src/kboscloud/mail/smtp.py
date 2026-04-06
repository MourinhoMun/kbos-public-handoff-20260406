from __future__ import annotations

import smtplib
from dataclasses import dataclass
from email.message import EmailMessage


@dataclass(frozen=True)
class SMTPConfig:
    host: str
    port: int
    user: str
    password: str
    from_email: str
    starttls: bool


def send_email(cfg: SMTPConfig, *, to_email: str, subject: str, text_body: str) -> None:
    msg = EmailMessage()
    msg["From"] = cfg.from_email
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(text_body)

    with smtplib.SMTP(cfg.host, cfg.port, timeout=30) as s:
        if cfg.starttls:
            s.starttls()
        s.login(cfg.user, cfg.password)
        s.send_message(msg)
