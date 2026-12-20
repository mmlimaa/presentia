from django.conf import settings
from twilio.rest import Client
from twilio.base.exceptions import TwilioRestException


def enviar_sms(numero: str, texto: str) -> tuple[bool, str]:
    """
    Envia SMS via Twilio.
    numero: 11 digitos (DDD + numero), sem +55.
    Retorna (ok, motivo). motivo é vazio quando ok=True.
    """
    to = f"+55{numero}"
    client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
    try:
        client.messages.create(
            body=texto,
            from_=settings.TWILIO_FROM_NUMBER,
            to=to,
        )
        return True, ""
    except TwilioRestException as e:
        codigo = e.code
        if codigo in (21211, 21614):
            return False, "numero_invalido"
        if codigo == 21610:
            return False, "opt_out"
        if codigo in (20429, 20500):
            return False, "limite_excedido"
        if codigo in (20003, 20005, 20422):
            return False, "nao_autorizado"
        if codigo == 21408:
            return False, "geo_bloqueado"
        return False, "indisponivel"
    except Exception:
        return False, "sem_conexao"
