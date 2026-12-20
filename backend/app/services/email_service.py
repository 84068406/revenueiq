from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage
from typing import Any, Dict

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.entities import EmailOutbox

settings = get_settings()
logger = logging.getLogger("revenueiq.email")


def _brand_html(title: str, intro: str, cta_label: str = "", cta_url: str = "", footer_note: str = "") -> str:
    cta_block = ""
    if cta_label and cta_url:
        cta_block = f"""
        <div style="margin:28px 0;">
          <a href="{cta_url}" style="background:#0284c7;color:#ffffff;padding:12px 24px;border-radius:8px;text-decoration:none;font-weight:600;display:inline-block;">
            {cta_label}
          </a>
        </div>
        <p style="font-size:12px;color:#64748b;word-break:break-all;">Or open this link directly:<br/>{cta_url}</p>
        """
    return f"""
    <!DOCTYPE html>
    <html>
    <body style="margin:0;padding:24px;background:#f4f7fb;font-family:Inter,system-ui,-apple-system,sans-serif;color:#0f172a;">
      <div style="max-width:560px;margin:0 auto;background:#ffffff;border:1px solid #e2e8f0;border-radius:14px;padding:32px;">
        <div style="font-size:18px;font-weight:700;color:#0284c7;letter-spacing:-0.02em;margin-bottom:4px;">RevenueIQ</div>
        <div style="font-size:11px;text-transform:uppercase;letter-spacing:0.12em;color:#64748b;margin-bottom:24px;">Enterprise Business Intelligence Platform</div>
        <h1 style="font-size:20px;margin:0 0 12px 0;color:#0f172a;">{title}</h1>
        <p style="font-size:14px;line-height:1.6;color:#334155;margin:0;">{intro}</p>
        {cta_block}
        <hr style="border:none;border-top:1px solid #e2e8f0;margin:28px 0 16px 0;" />
        <p style="font-size:12px;color:#64748b;margin:0;">{footer_note or "If you did not request this email, you can safely ignore it."}</p>
        <p style="font-size:11px;color:#94a3b8;margin:8px 0 0 0;">Designed &amp; Developed by Shubham Pathak</p>
      </div>
    </body>
    </html>
    """


def send_branded_email(
    db: Session,
    to_email: str,
    subject: str,
    template_type: str,
    title: str,
    intro: str,
    cta_label: str = "",
    cta_url: str = "",
    footer_note: str = "",
) -> Dict[str, Any]:
    """Send email via configured SMTP or Resend. Honestly records dev-only status if no provider is configured."""
    html = _brand_html(title, intro, cta_label, cta_url, footer_note)
    provider = settings.EMAIL_PROVIDER.lower().strip()
    delivery_status = "logged_dev_only"
    error_detail = ""

    if provider == "smtp" and settings.SMTP_HOST:
        try:
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = settings.EMAIL_FROM
            msg["To"] = to_email
            msg.set_content(f"{title}\n\n{intro}\n\n{cta_url}")
            msg.add_alternative(html, subtype="html")
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
                if settings.SMTP_USE_TLS:
                    server.starttls()
                if settings.SMTP_USER and settings.SMTP_PASSWORD:
                    server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                server.send_message(msg)
            delivery_status = "sent"
        except Exception as exc:
            delivery_status = "failed"
            error_detail = str(exc)[:300]
            logger.warning("SMTP delivery failed for %s: %s", to_email, exc)
    elif provider == "resend" and settings.RESEND_API_KEY:
        try:
            r = httpx.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {settings.RESEND_API_KEY}"},
                json={"from": settings.EMAIL_FROM, "to": [to_email], "subject": subject, "html": html},
                timeout=10,
            )
            if r.status_code < 300:
                delivery_status = "sent"
            else:
                delivery_status = "failed"
                error_detail = r.text[:300]
        except Exception as exc:
            delivery_status = "failed"
            error_detail = str(exc)[:300]
            logger.warning("Resend delivery failed for %s: %s", to_email, exc)
    else:
        provider = "unconfigured"
        logger.info("[EMAIL DEV OUTBOX] to=%s subject=%s url=%s", to_email, subject, cta_url)

    record = EmailOutbox(
        to_email=to_email,
        subject=subject,
        template_type=template_type,
        delivery_status=delivery_status,
        provider=provider,
        error_detail=error_detail,
        action_url=cta_url if delivery_status != "sent" else "",
    )
    db.add(record)
    db.commit()
    return {
        "delivered": delivery_status == "sent",
        "delivery_status": delivery_status,
        "provider": provider,
        "configured": provider != "unconfigured",
    }
