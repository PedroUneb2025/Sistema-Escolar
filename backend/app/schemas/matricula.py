from datetime import time

from pydantic import BaseModel, ConfigDict

from app.models.turma import DiaSemana, SituacaoMatricula


class MatriculaCreate(BaseModel):
    id_turma: int
    # Aluno logado: ignorado/validado (a matrícula é sempre dele mesmo).
    # Secretaria/Admin: obrigatório (quem será matriculado).
    id_aluno: int | None = None


class MatriculaRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_matricula_turma: int
    id_aluno: int
    id_turma: int
    nota_final: float | None
    frequencia: float | None
    situacao: SituacaoMatricula


class EncontroMatricula(BaseModel):
    """Um encontro semanal da turma em que o aluno está matriculado."""

    dia_semana: DiaSemana
    hora_inicio: time
    hora_fim: time
    sala_codigo: str


class MatriculaDetalhe(BaseModel):
    """Uma matrícula do aluno já com os dados da turma (para o painel de consulta)."""

    id_matricula_turma: int
    id_turma: int
    codigo_turma: str
    semestre_letivo: str
    disciplina_codigo: str
    disciplina_nome: str
    professor_nome: str
    # Todos os encontros da turma. Os 4 campos abaixo repetem o 1º (contrato antigo).
    encontros: list[EncontroMatricula] = []
    sala_codigo: str | None = None
    dia_semana: DiaSemana | None = None
    hora_inicio: time | None = None
    hora_fim: time | None = None
    nota_1: float | None = None
    nota_2: float | None = None
    nota_3: float | None = None
    nota_final: float | None
    frequencia: float | None
    situacao: SituacaoMatricula
    # O que a regra indica hoje (só enquanto cursando): aprovado, reprovado_nota ou reprovado_falta.
    situacao_prevista: str | None = None
