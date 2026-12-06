from datetime import date

from sqlalchemy import Boolean, Date, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.curriculo import Curso


class PeriodoLetivo(Base):
    __tablename__ = "periodo_letivo"

    id_periodo: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    # Mesmo texto que turma.semestre_letivo (ex.: "2026.2").
    codigo: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    data_inicio: Mapped[date] = mapped_column(Date, nullable=False)
    data_fim: Mapped[date] = mapped_column(Date, nullable=False)
    atual: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class OfertaCurso(Base):
    """O curso num período letivo: é onde se monta a grade (as matérias ofertadas)."""

    __tablename__ = "oferta_curso"
    __table_args__ = (UniqueConstraint("id_curso", "id_periodo", name="uk_oferta_curso_periodo"),)

    id_oferta: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    id_curso: Mapped[int] = mapped_column(ForeignKey("curso.id_curso"), nullable=False)
    id_periodo: Mapped[int] = mapped_column(ForeignKey("periodo_letivo.id_periodo"), nullable=False)

    curso: Mapped[Curso] = relationship(lazy="joined")
    periodo: Mapped[PeriodoLetivo] = relationship(lazy="joined")
