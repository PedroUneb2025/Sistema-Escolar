# S5-03: o professor logado consulta o próprio cadastro e as próprias turmas.
# Router separado: professores.py exige perfil de gestor. No main.py este router
# PRECISA vir ANTES do professores.router; senão "/professores/me" cai em
# "/professores/{id_professor}" e dá 422.
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_perfis
from app.api.routes.turmas import _encontros_por_turma, _para_read, _select_turmas
from app.db.session import get_db
from app.models.pessoas import Professor
from app.models.turma import StatusTurma, Turma
from app.models.usuario import StatusUsuario, Usuario
from app.schemas.turma import TurmaRead
from app.services.turma_regras import RegraTurmaError, normalizar_status

router = APIRouter(prefix="/professores", tags=["professores"])

somente_professor = Depends(require_perfis("PROFESSOR"))


class ProfessorPerfil(BaseModel):
    """Dados do próprio professor. O CPF não sai por aqui."""

    id_professor: int
    email: str
    status: StatusUsuario
    matricula_funcional: str
    nome_completo: str
    titulacao: str | None = None
    id_departamento: int | None = None


def _meu_professor(db: Session, usuario: Usuario) -> Professor:
    professor = db.scalar(select(Professor).where(Professor.id_usuario == usuario.id_usuario))
    if professor is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cadastro de professor não encontrado")
    return professor


@router.get("/me", response_model=ProfessorPerfil)
def meu_cadastro(usuario: Usuario = somente_professor, db: Session = Depends(get_db)):
    professor = _meu_professor(db, usuario)
    return ProfessorPerfil(
        id_professor=professor.id_professor,
        email=usuario.email,
        status=usuario.status,
        matricula_funcional=professor.matricula_funcional,
        nome_completo=professor.nome_completo,
        titulacao=professor.titulacao,
        id_departamento=professor.id_departamento,
    )


@router.get("/me/turmas", response_model=list[TurmaRead])
def minhas_turmas(
    semestre: str | None = Query(default=None, description="Ex.: 2026.2"),
    status_turma: str | None = Query(default=None, alias="status"),
    usuario: Usuario = somente_professor,
    db: Session = Depends(get_db),
):
    """Turmas do professor logado (todas as dele, em qualquer status), com encontros e vagas."""
    professor = _meu_professor(db, usuario)
    stmt = (
        _select_turmas()
        .where(Turma.id_professor == professor.id_professor)
        .order_by(Turma.semestre_letivo.desc(), Turma.codigo_turma)
    )
    if semestre:
        stmt = stmt.where(Turma.semestre_letivo == semestre)
    if status_turma:
        try:
            stmt = stmt.where(Turma.status == StatusTurma(normalizar_status(status_turma)))
        except RegraTurmaError as e:
            raise HTTPException(e.status_code, e.detail)
    linhas = db.execute(stmt).all()
    encontros = _encontros_por_turma(db, [linha.id_turma for linha in linhas])
    return [_para_read(linha, encontros[linha.id_turma]) for linha in linhas]
