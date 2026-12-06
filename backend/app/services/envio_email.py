import logging
import smtplib
from email.message import EmailMessage

from app.core.config import settings

logger = logging.getLogger("uvicorn.error")


def enviar_email(destino: str, assunto: str, corpo: str) -> None:
    """Sem SMTP configurado, o e-mail inteiro (com o link) vai para o log do servidor."""
    if not settings.SMTP_HOST:
        logger.warning("SMTP não configurado. E-mail para %s | %s\n%s", destino, assunto, corpo)
        return
    try:
        msg = EmailMessage()
        msg["From"] = settings.SMTP_FROM or settings.SMTP_USER
        msg["To"] = destino
        msg["Subject"] = assunto
        msg.set_content(corpo)
        if settings.SMTP_PORT == 465:
            servidor = smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10)
        else:
            servidor = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10)
            servidor.starttls()
        with servidor:
            if settings.SMTP_USER:
                servidor.login(settings.SMTP_USER, settings.SMTP_PASSWORD or "")
            servidor.send_message(msg)
    except Exception:
        # Roda em segundo plano: uma falha aqui não pode mudar a resposta (que é sempre neutra).
        logger.exception("Falha ao enviar e-mail para %s", destino)