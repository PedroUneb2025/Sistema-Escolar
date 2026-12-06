# Destino: backend/app/models/redefinicao_senha.py
from datetime import datetime

from sqlalchemy import CHAR, DateTime, ForeignKey, Index, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class RedefinicaoSenha(Base):
    """Pedido de recuperação de senha (S5-21).

    Só o HASH do token é gravado (SHA-256 em hexadecimal, 64 caracteres). O token em si
    vai apenas no link do e-mail. Cada token vale uma vez e expira em 30 minutos.
    """

    __tablename__ = "redefinicao_senha"
    __table_args__ = (Index("idx_redefinicao_token_hash", "token_hash"),)

    id_redefinicao: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    id_usuario: Mapped[int] = mapped_column(
        ForeignKey("usuario.id_usuario", name="fk_rs_usuario", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    expira_em: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    usado_em: Mapped[datetime | None] = mapped_column(DateTime)
    criado_em: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
