# Destino: backend/app/models/professor_disciplina.py
from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ProfessorDisciplina(Base):
    """Professor habilitado a lecionar uma disciplina (S5-08)."""

    __tablename__ = "professor_disciplina"

    id_professor: Mapped[int] = mapped_column(
        ForeignKey("professor.id_professor", name="fk_pd_professor", ondelete="CASCADE"), primary_key=True
    )
    id_disciplina: Mapped[int] = mapped_column(
        ForeignKey("disciplina.id_disciplina", name="fk_pd_disciplina", ondelete="CASCADE"), primary_key=True
    )
