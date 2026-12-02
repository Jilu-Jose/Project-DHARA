"""Alert message templates (EN/HI), CAP 1.2 export, and channel dispatch."""
from __future__ import annotations
import logging
import smtplib
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.message import EmailMessage
import httpx
from .config import Settings
from .providers import IST

log = logging.getLogger("dhara.alert")
LEVEL_EN = {1: "WATCH", 2: "WARNING"}
LEVEL_HI = {1: "निगरानी (वॉच)", 2: "चेतावनी"}


def build_messages(name: str, name_hi: str | None, level: int, p: float, valid_date: str) -> tuple[str, str]:
    pct = round(p * 100)
    d = datetime.strptime(valid_date, "%Y-%m-%d").strftime("%d-%m-%Y")
    en = (f"FLASH FLOOD {LEVEL_EN.get(level, 'NOTICE')}: {pct}% probability of a flash flood in the {name} sub-basin on {d}. "
          "Stay away from rivers and nullahs and follow instructions from the district administration.")
    hi = (f"फ्लैश फ्लड {LEVEL_HI.get(level, 'सूचना')}: {d} को {name_hi or name} उप-बेसिन में फ्लैश फ्लड की {pct}% संभावना है। "
          "नदियों और नालों से दूर रहें तथा जिला प्रशासन के निर्देशों का पालन करें।")
    return en, hi


def ist_day_bounds(valid_date: str) -> tuple[datetime, datetime]:
    d = datetime.strptime(valid_date, "%Y-%m-%d")
    start = d.replace(tzinfo=IST)
    end = start.replace(hour=23, minute=59, second=59)
    return start.astimezone(timezone.utc), end.astimezone(timezone.utc)


def available_channels(s: Settings) -> list[dict]:
    return [
        {"key": "email", "label": "Email", "configured": bool(s.smtp_host and s.email_recipients)},
        {"key": "webhook", "label": "Webhook (CAP / integrations)", "configured": bool(s.webhook_url)},
        {"key": "sms", "label": "SMS gateway", "configured": bool(s.sms_gateway_url and s.sms_recipients)},
        {"key": "log", "label": "Audit log only", "configured": True},
    ]


def cap_xml(alert, sb_name: str, polygon: list | None, s: Settings) -> str:
    ns = "urn:oasis:names:tc:emergency:cap:1.2"
    ET.register_namespace("", ns)
    root = ET.Element(f"{{{ns}}}alert")
    def sub(parent, tag, text=None):
        e = ET.SubElement(parent, f"{{{ns}}}{tag}")
        if text is not None:
            e.text = str(text)
        return e
    sub(root, "identifier", f"DHARA-{alert.id}-{int((alert.created_at or datetime.now(timezone.utc)).timestamp())}")
    sub(root, "sender", s.sender_id)
    sub(root, "sent", (alert.dispatched_at or alert.created_at or datetime.now(timezone.utc)).astimezone(IST).isoformat(timespec="seconds"))
    sub(root, "status", "Actual")
    sub(root, "msgType", "Alert")
    sub(root, "scope", "Public")
    for lang, text in (("en-IN", alert.message_en), ("hi-IN", alert.message_hi)):
        info = sub(root, "info")
        sub(info, "language", lang)
        sub(info, "category", "Met")
        sub(info, "event", "Flash flood")
        sub(info, "urgency", "Expected")
        sub(info, "severity", "Severe" if alert.level >= 2 else "Moderate")
        sub(info, "certainty", "Likely" if alert.probability >= 0.5 else "Possible")
        sub(info, "effective", alert.valid_from.astimezone(IST).isoformat(timespec="seconds"))
        sub(info, "expires", alert.valid_to.astimezone(IST).isoformat(timespec="seconds"))
        sub(info, "senderName", "DHARA early warning")
        sub(info, "headline", text[:160])
        sub(info, "description", text)
        area = sub(info, "area")
        sub(area, "areaDesc", sb_name)
        if polygon:
            sub(area, "polygon", " ".join(f"{lat},{lon}" for lon, lat in polygon))  # CAP uses "lat,lon"
    return ET.tostring(root, encoding="unicode", xml_declaration=False)


def dispatch(alert, channels: list[str], s: Settings) -> list[dict]:
    """Send an approved alert over the requested channels. Each result: {channel, ok, detail}."""
    out = []
    payload = {"id": alert.id, "subbasin_id": alert.subbasin_id, "level": alert.level, "probability": alert.probability,
               "message_en": alert.message_en, "message_hi": alert.message_hi,
               "valid_from": alert.valid_from.isoformat(), "valid_to": alert.valid_to.isoformat()}
    for ch in channels:
        try:
            if ch == "log":
                out.append({"channel": ch, "ok": True, "detail": "recorded in audit log"})
            elif ch == "webhook":
                if not s.webhook_url:
                    raise RuntimeError("WEBHOOK_URL not configured")
                r = httpx.post(s.webhook_url, json=payload, timeout=10)
                r.raise_for_status()
                out.append({"channel": ch, "ok": True, "detail": f"HTTP {r.status_code}"})
            elif ch == "sms":
                if not (s.sms_gateway_url and s.sms_recipients):
                    raise RuntimeError("SMS gateway not configured")
                r = httpx.post(s.sms_gateway_url, json={"to": [x.strip() for x in s.sms_recipients.split(",") if x.strip()],
                                                        "text": alert.message_hi + "\n" + alert.message_en}, timeout=10)
                r.raise_for_status()
                out.append({"channel": ch, "ok": True, "detail": f"HTTP {r.status_code}"})
            elif ch == "email":
                if not (s.smtp_host and s.email_recipients):
                    raise RuntimeError("SMTP not configured")
                m = EmailMessage()
                m["Subject"] = f"[DHARA] Flash flood {LEVEL_EN.get(alert.level, '')} - sub-basin {alert.subbasin_id}"
                m["From"], m["To"] = s.sender_id, s.email_recipients
                m.set_content(alert.message_en + "\n\n" + alert.message_hi)
                with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=15) as srv:
                    srv.starttls()
                    if s.smtp_user:
                        srv.login(s.smtp_user, s.smtp_password)
                    srv.send_message(m)
                out.append({"channel": ch, "ok": True, "detail": "sent"})
            else:
                raise RuntimeError("unknown channel")
        except Exception as e:  # one failing channel must not block the others
            log.warning("dispatch %s failed: %s", ch, e)
            out.append({"channel": ch, "ok": False, "detail": str(e)[:200]})
    return out
