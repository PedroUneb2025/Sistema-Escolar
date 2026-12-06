# Destino: backend/app/models/sequencia.py
from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Sequencia(Base):
    """Contador por tipo e ano, para gerar números sem repetir (S5-04 e S5-05).

    Exemplos de linha: ('aluno', 2026, 17), ('professor', 2026, 3), ('disciplina', 0, 12).
    A geração deve acontecer na mesma transação do cadastro, com a linha travada.
    """

    __tablename__ = "sequencia"

    tipo: Mapped[str] = mapped_column(String(50), primary_key=True)
    ano: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    ultimo: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
