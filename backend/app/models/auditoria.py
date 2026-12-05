from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _agora_utc() -> datetime:
    # Guardado sem fuso (DATETIME do MySQL), sempre em UTC.
    return datetime.now(timezone.utc).replace(tzinfo=None)


class LogAuditoria(Base):
    """Quem fez o quê e quando (ex.: encerrar uma turma). Tabela criada pelo DBA."""

    __tablename__ = "log_auditoria"
    __table_args__ = (
        Index("idx_auditoria_entidade", "entidade", "id_entidade"),
        Index("idx_auditoria_usuario", "id_usuario", "criado_em"),
    )

    id_log: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    id_usuario: Mapped[int | None] = mapped_column(ForeignKey("usuario.id_usuario", ondelete="SET NULL"))
    acao: Mapped[str] = mapped_column(String(80), nullable=False)
    entidade: Mapped[str] = mapped_column(String(80), nullable=False)
    id_entidade: Mapped[int | None]
    detalhes: Mapped[dict | None] = mapped_column(JSON)
    criado_em: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=_agora_utc)
