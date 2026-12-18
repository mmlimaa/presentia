import requests
from django.conf import settings


def enviar_whatsapp(numero: str, texto: str) -> bool:
    """
    Envia mensagem de texto via Evolution GO.
    numero: apenas digitos, com DDI (ex: 5511999999999).
    """
    url = f"{settings.EVOLUTION_GO_URL}/send/text"
    headers = {
        "Content-Type": "application/json",
        "apikey": settings.EVOLUTION_GO_APIKEY,
    }
    payload = {"number": numero, "text": texto}
    try:
        resp = requests.post(url, json=payload, headers=headers, timeout=10)
        return resp.status_code == 200
    except requests.RequestException:
        return False
