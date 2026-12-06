import enum
from datetime import date, time

from sqlalchemy import CheckConstraint, Date, ForeignKey, Index, Integer, Numeric, String, Text, Time, UniqueConstraint
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.curriculo import Disciplina
from app.models.oferta import OfertaCurso
from app.models.pessoas import Professor
from app.models.sala import Sala


class DiaSemana(str, enum.Enum):
    SEG = "SEG"
    TER = "TER"
    QUA = "QUA"
    QUI = "QUI"
    SEX = "SEX"
    SAB = "SAB"


class StatusTurma(str, enum.Enum):
    """Ciclo de vida da matéria ofertada (regras de transição em turma_regras.py)."""

    planejada = "planejada"
    aberta = "aberta"  # única que aceita matrícula
    em_andamento = "em andamento"
    encerrada = "encerrada"
    cancelada = "cancelada"


class NaturezaTurma(str, enum.Enum):
    obrigatoria = "obrigatoria"
    optativa = "optativa"


class SituacaoMatricula(str, enum.Enum):
    matriculado = "matriculado"
    aprovado = "aprovado"
    reprovado_nota = "reprovado_nota"
    reprovado_falta = "reprovado_falta"
    trancado = "trancado"


class Turma(Base):
    """Matéria ofertada. Dia, horário e sala ficam nos encontros (turma_horario)."""

    __tablename__ = "turma"
    # Índice criado pelo DBA (Sprint 3). Precisa estar declarado aqui, senão
    # o Alembic (autogenerate) propõe apagá-lo.
    __table_args__ = (
        Index("idx_turma_professor_oferta", "semestre_letivo", "id_professor", "id_disciplina"),
    )

    id_turma: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    id_disciplina: Mapped[int] = mapped_column(ForeignKey("disciplina.id_disciplina"), nullable=False)
    id_professor: Mapped[int] = mapped_column(ForeignKey("professor.id_professor"), nullable=False)
    # Oferta do curso a que a matéria pertence (grade). Nula nas turmas antigas.
    id_oferta: Mapped[int | None] = mapped_column(ForeignKey("oferta_curso.id_oferta"))
    semestre_letivo: Mapped[str] = mapped_column(String(10), nullable=False)
    # Semestre do curso em que a matéria é cursada (1, 2, ...) e a turma do grupo ("A").
    semestre_curso: Mapped[int | None] = mapped_column(Integer)
    codigo_turma: Mapped[str] = mapped_column(String(20), nullable=False)
    identificador: Mapped[str | None] = mapped_column(String(30))
    natureza: Mapped[NaturezaTurma | None] = mapped_column(
        SAEnum(NaturezaTurma, native_enum=True, values_callable=lambda e: [m.value for m in e])
    )
    vagas_totais: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[StatusTurma] = mapped_column(
        SAEnum(StatusTurma, native_enum=True, values_callable=lambda e: [m.value for m in e]),
        nullable=False,
        default=StatusTurma.planejada,
        server_default=StatusTurma.planejada.value,
    )

    disciplina: Mapped[Disciplina] = relationship(lazy="joined")
    professor: Mapped[Professor] = relationship(lazy="joined")
    oferta: Mapped[OfertaCurso | None] = relationship(lazy="select")
    encontros: Mapped[list["TurmaHorario"]] = relationship(
        back_populates="turma",
        cascade="all, delete-orphan",
        order_by="TurmaHorario.id_turma_horario",
        lazy="select",
    )


class TurmaHorario(Base):
    """Um encontro semanal da turma: dia, início, fim e sala."""

    __tablename__ = "turma_horario"
    __table_args__ = (
        Index("idx_th_sala_dia_horario", "id_sala", "dia_semana", "hora_inicio", "hora_fim"),
        Index("idx_th_turma", "id_turma"),
    )

    id_turma_horario: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    id_turma: Mapped[int] = mapped_column(ForeignKey("turma.id_turma", ondelete="CASCADE"), nullable=False)
    id_sala: Mapped[int] = mapped_column(ForeignKey("sala.id_sala"), nullable=False)
    dia_semana: Mapped[DiaSemana] = mapped_column(
        SAEnum(DiaSemana, native_enum=True, values_callable=lambda e: [m.value for m in e]),
        nullable=False,
    )
    hora_inicio: Mapped[time] = mapped_column(Time, nullable=False)
    hora_fim: Mapped[time] = mapped_column(Time, nullable=False)

    turma: Mapped[Turma] = relationship(back_populates="encontros")
    sala: Mapped[Sala] = relationship(lazy="joined")


class MatriculaTurma(Base):
    __tablename__ = "matricula_turma"
    __table_args__ = (
        UniqueConstraint("id_aluno", "id_turma", name="uk_aluno_turma"),
        # Índices criados pelo DBA (Sprint 3), para relatórios e histórico do aluno.
        Index("idx_matricula_turma_relatorio", "id_turma", "situacao", "frequencia"),
        Index("idx_matricula_aluno_desempenho", "id_aluno", "situacao", "nota_final"),
    )

    id_matricula_turma: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    id_aluno: Mapped[int] = mapped_column(ForeignKey("aluno.id_aluno"), nullable=False)
    id_turma: Mapped[int] = mapped_column(ForeignKey("turma.id_turma"), nullable=False)
    # Notas das avaliações (0 a 10). nota_final guarda a média das lançadas.
    nota_1: Mapped[float | None] = mapped_column(Numeric(4, 2))
    nota_2: Mapped[float | None] = mapped_column(Numeric(4, 2))
    nota_3: Mapped[float | None] = mapped_column(Numeric(4, 2))
    nota_final: Mapped[float | None] = mapped_column(Numeric(4, 2))
    frequencia: Mapped[float | None] = mapped_column(Numeric(5, 2))
    situacao: Mapped[SituacaoMatricula] = mapped_column(
        SAEnum(SituacaoMatricula, native_enum=True, values_callable=lambda e: [m.value for m in e]),
        nullable=False,
        default=SituacaoMatricula.matriculado,
    )


class FrequenciaAula(Base):
    """Chamada: faltas de um aluno numa data de aula (uma linha por matrícula e data)."""

    __tablename__ = "frequencia_aula"
    __table_args__ = (
        UniqueConstraint("id_matricula_turma", "data_aula", name="uk_frequencia_matricula_data"),
        CheckConstraint("quantidade_faltas >= 0", name="chk_faltas_nao_negativas"),
        Index("idx_frequencia_matricula_data", "id_matricula_turma", "data_aula", "quantidade_faltas"),
    )

    id_frequencia: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    id_matricula_turma: Mapped[int] = mapped_column(
        ForeignKey("matricula_turma.id_matricula_turma", ondelete="CASCADE"), nullable=False
    )
    data_aula: Mapped[date] = mapped_column(Date, nullable=False)
    quantidade_faltas: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    conteudo_ministrado: Mapped[str | None] = mapped_column(Text)
    justificativa: Mapped[str | None] = mapped_column(String(255))