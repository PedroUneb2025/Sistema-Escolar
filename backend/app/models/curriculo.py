from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

TURNOS = ("matutino", "vespertino", "noturno", "integral")


class Departamento(Base):
    __tablename__ = "departamento"

    id_departamento: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    nome: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    sigla: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)


class Curso(Base):
    __tablename__ = "curso"

    id_curso: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    # Departamento dono do curso: de lá vêm os professores sugeridos na oferta.
    id_departamento: Mapped[int | None] = mapped_column(ForeignKey("departamento.id_departamento"))
    codigo: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    nome: Mapped[str] = mapped_column(String(120), nullable=False)
    grau: Mapped[str] = mapped_column(String(50), nullable=False)
    turno: Mapped[str | None] = mapped_column(
        SAEnum(*TURNOS, name="turno_curso", native_enum=True)
    )
    duracao_semestres: Mapped[int | None] = mapped_column(Integer)


class Disciplina(Base):
    __tablename__ = "disciplina"

    id_disciplina: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    codigo: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    nome: Mapped[str] = mapped_column(String(120), nullable=False)
    # Base da fórmula de frequência (chamada). Sem ela a frequência não é calculada.
    carga_horaria: Mapped[int | None] = mapped_column(Integer)
    ementa: Mapped[str | None] = mapped_column(Text)


class MatrizCurricular(Base):
    __tablename__ = "matriz_curricular"
    __table_args__ = (UniqueConstraint("id_curso", "versao_ano", name="uk_matriz_curso_versao"),)

    id_matriz: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    id_curso: Mapped[int] = mapped_column(ForeignKey("curso.id_curso"), nullable=False)
    versao_ano: Mapped[str] = mapped_column(String(10), nullable=False)
    carga_horaria_total: Mapped[int] = mapped_column(Integer, nullable=False)
    # Regra "só uma matriz ativa por curso": o MySQL não permite trigger
    # modificando a própria tabela que a disparou (erro 1442), então essa
    # regra é garantida na aplicação (ver api/routes/curriculo.py), não por
    # trigger. As triggers originais do DBA foram removidas do banco.
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    curso: Mapped["Curso"] = relationship(lazy="joined")


class MatrizDisciplina(Base):
    __tablename__ = "matriz_disciplina"

    id_matriz: Mapped[int] = mapped_column(
        ForeignKey("matriz_curricular.id_matriz", ondelete="RESTRICT"), primary_key=True
    )
    id_disciplina: Mapped[int] = mapped_column(
        ForeignKey("disciplina.id_disciplina", ondelete="RESTRICT"), primary_key=True
    )
    semestre_ideal: Mapped[int] = mapped_column(Integer, nullable=False)
    carga_horaria: Mapped[int] = mapped_column(Integer, nullable=False)
    obrigatoria: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    disciplina: Mapped["Disciplina"] = relationship(lazy="joined")
