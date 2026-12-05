# Destino: backend/app/core/security.py (substitui o arquivo atual)
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

_hasher = PasswordHash.recommended()  # argon2


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, senha_hash: str) -> bool:
    return _hasher.verify(password, senha_hash)


def emitir_token(id_usuario: int, perfis: list[str]) -> tuple[str, datetime]:
    """Gera o token e devolve também o instante (UTC) em que ele expira.

    A sessão dura ACCESS_TOKEN_EXPIRE_MINUTES (30 por padrão), contados do login e sem
    renovação. O instante é arredondado para segundos inteiros, que é a precisão do campo
    `exp` do JWT: assim o horário que o front mostra é exatamente o que a API confere.
    """
    expira_em = (
        datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    ).replace(microsecond=0)
    payload = {"sub": str(id_usuario), "perfis": perfis, "exp": expira_em}
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM), expira_em


def create_access_token(id_usuario: int, perfis: list[str]) -> str:
    """Mantida para quem só precisa do token (testes e outros módulos)."""
    return emitir_token(id_usuario, perfis)[0]


def decode_access_token(token: str) -> dict:
    # Deixa jwt.ExpiredSignatureError / jwt.InvalidTokenError propagarem;
    # quem chama (deps.py) decide o HTTPException.
    return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
