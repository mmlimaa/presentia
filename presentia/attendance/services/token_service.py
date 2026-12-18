import secrets
from django.core.cache import caches

cache = caches['token_cache']

TOKEN_TTL = 120  # segundos


def gerar_token(telefone: str) -> str:
    """Gera token de 6 digitos e armazena no cache com TTL de 120s."""
    token = f"{secrets.randbelow(1000000):06d}"
    cache.set(f"consulta_token:{telefone}", token, timeout=TOKEN_TTL)
    return token


def validar_token(telefone: str, token_digitado: str) -> bool:
    """Valida token de uso unico. Retorna True se valido e consome o token."""
    token_salvo = cache.get(f"consulta_token:{telefone}")
    if not token_salvo or token_salvo != token_digitado:
        return False
    cache.delete(f"consulta_token:{telefone}")
    return True
