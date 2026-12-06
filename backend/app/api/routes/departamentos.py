# S5-12: cadastro de departamentos (um curso e um professor pertencem a um departamento).
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_perfis
from app.db.session import get_db
from app.models.curriculo import Curso, Departamento
from app.models.pessoas import Professor
from app.schemas.departamento import DepartamentoRead, DepartamentoWrite

router = APIRouter(prefix="/departamentos", tags=["departamentos"])

leitura = Depends(get_current_user)
escrita = Depends(require_perfis("SECRETARIA", "COORDENACAO", "ADMIN"))


def _ou_404(db: Session, id_departamento: int) -> Departamento:
    departamento = db.get(Departamento, id_departamento)
    if departamento is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Departamento não encontrado")
    return departamento


def _checar_duplicidade(db: Session, nome: str, sigla: str, ignorar_id: int | None = None) -> None:
    for coluna, valor, rotulo in ((Departamento.nome, nome, "nome"), (Departamento.sigla, sigla, "sigla")):
        stmt = select(Departamento.id_departamento).where(func.lower(coluna) == valor.lower())
        if ignorar_id is not None:
            stmt = stmt.where(Departamento.id_departamento != ignorar_id)
        if db.scalar(stmt) is not None:
            raise HTTPException(status.HTTP_409_CONFLICT, f"Já existe um departamento com esse {rotulo}")


@router.get("", response_model=list[DepartamentoRead], dependencies=[leitura])
def listar_departamentos(
    busca: str | None = Query(default=None, max_length=100, description="Nome ou sigla"),
    limite: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(Departamento).order_by(Departamento.nome).limit(limite).offset(offset)
    if busca and busca.strip():
        padrao = f"%{busca.strip()}%"
        stmt = stmt.where(or_(Departamento.nome.ilike(padrao), Departamento.sigla.ilike(padrao)))
    return db.scalars(stmt).all()


@router.get("/{id_departamento}", response_model=DepartamentoRead, dependencies=[leitura])
def obter_departamento(id_departamento: int, db: Session = Depends(get_db)):
    return _ou_404(db, id_departamento)


@router.post("", response_model=DepartamentoRead, status_code=status.HTTP_201_CREATED, dependencies=[escrita])
def criar_departamento(dados: DepartamentoWrite, db: Session = Depends(get_db)):
    _checar_duplicidade(db, dados.nome, dados.sigla)
    departamento = Departamento(nome=dados.nome, sigla=dados.sigla)
    db.add(departamento)
    try:
        db.commit()
    except IntegrityError:  # corrida entre duas requisições
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe um departamento com esse nome ou sigla")
    db.refresh(departamento)
    return departamento


@router.put("/{id_departamento}", response_model=DepartamentoRead, dependencies=[escrita])
def editar_departamento(id_departamento: int, dados: DepartamentoWrite, db: Session = Depends(get_db)):
    departamento = _ou_404(db, id_departamento)
    _checar_duplicidade(db, dados.nome, dados.sigla, ignorar_id=id_departamento)
    departamento.nome = dados.nome
    departamento.sigla = dados.sigla
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe um departamento com esse nome ou sigla")
    db.refresh(departamento)
    return departamento


@router.delete("/{id_departamento}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[escrita])
def excluir_departamento(id_departamento: int, db: Session = Depends(get_db)):
    departamento = _ou_404(db, id_departamento)
    cursos = db.scalar(select(func.count()).select_from(Curso).where(Curso.id_departamento == id_departamento))
    professores = db.scalar(
        select(func.count()).select_from(Professor).where(Professor.id_departamento == id_departamento)
    )
    if cursos or professores:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Não é possível excluir: o departamento tem {cursos} curso(s) e {professores} professor(es) vinculados",
        )
    db.delete(departamento)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
