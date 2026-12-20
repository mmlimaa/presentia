import requests
from django.conf import settings


def enviar_whatsapp(numero: str, texto: str) -> tuple[bool, str]:
    """
    Envia mensagem de texto via Evolution GO.
    numero: apenas digitos, com DDI (ex: 5511999999999).
    Retorna (ok, motivo). motivo é vazio quando ok=True.
    """
    url = f"{settings.EVOLUTION_GO_URL}/send/text"
    headers = {
        "Content-Type": "application/json",
        "apikey": settings.EVOLUTION_GO_APIKEY,
    }
    payload = {"number": numero, "text": texto}
    try:
        resp = requests.post(url, json=payload, headers=headers, timeout=10)
    except requests.RequestException:
        return False, "sem_conexao"

    if resp.status_code == 200:
        return True, ""

    try:
        corpo = resp.json()
    except ValueError:
        corpo = {}
    erro = str(corpo.get("error", "")).lower()

    if "463" in erro or "timelock" in erro or "reachout" in erro:
        return False, "whatsapp_bloqueado"
    if "client is nil" in erro:
        return False, "whatsapp_desconectado"
    if resp.status_code in (401, 403):
        return False, "whatsapp_nao_autorizado"
    return False, "whatsapp_indisponivel"
