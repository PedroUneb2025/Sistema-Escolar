from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_perfis
from app.db.session import get_db
from app.models.curriculo import Curso, Departamento, Disciplina, MatrizCurricular, MatrizDisciplina
from app.models.pessoas import Professor
from app.models.professor_disciplina import ProfessorDisciplina
from app.services.numeracao import gerar_codigo_disciplina
from app.schemas.curriculo import (
    CursoCreate,
    CursoRead,
    CursoUpdate,
    DisciplinaCreate,
    DisciplinaRead,
    DisciplinaUpdate,
    MatrizCurricularCreate,
    MatrizCurricularRead,
    MatrizCurricularUpdate,
    MatrizDisciplinaCreate,
    MatrizDisciplinaRead,
    ProfessorHabilitadoCreate,
    ProfessorHabilitadoRead,
)

router = APIRouter(tags=["curriculo"])

# Quem pode ler a estrutura curricular: qualquer usuário autenticado
# (aluno/professor consultam, secretaria/admin gerenciam).
pode_ler = Depends(get_current_user)
# Quem pode criar/editar/excluir: secretaria, coordenação e admin.
pode_escrever = Depends(require_perfis("SECRETARIA", "COORDENACAO", "ADMIN"))


def _buscar_ou_404(db: Session, model, pk_valor: int, pk_nome: str, rotulo: str):
    obj = db.get(model, pk_valor)
    if obj is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{rotulo} não encontrado(a)")
    return obj


def _checar_departamento(db: Session, id_departamento: int | None) -> None:
    if id_departamento is not None and db.get(Departamento, id_departamento) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Departamento não encontrado")


# =========================== Curso ===========================

@router.get("/cursos", response_model=list[CursoRead], dependencies=[pode_ler])
def listar_cursos(db: Session = Depends(get_db)):
    return db.scalars(select(Curso)).all()


@router.get("/cursos/{id_curso}", response_model=CursoRead, dependencies=[pode_ler])
def obter_curso(id_curso: int, db: Session = Depends(get_db)):
    return _buscar_ou_404(db, Curso, id_curso, "id_curso", "Curso")


@router.post("/cursos", response_model=CursoRead, status_code=status.HTTP_201_CREATED, dependencies=[pode_escrever])
def criar_curso(dados: CursoCreate, db: Session = Depends(get_db)):
    _checar_departamento(db, dados.id_departamento)
    curso = Curso(**dados.model_dump())
    db.add(curso)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe um curso com esse código")
    db.refresh(curso)
    return curso


@router.put("/cursos/{id_curso}", response_model=CursoRead, dependencies=[pode_escrever])
def atualizar_curso(id_curso: int, dados: CursoUpdate, db: Session = Depends(get_db)):
    curso = _buscar_ou_404(db, Curso, id_curso, "id_curso", "Curso")
    if "id_departamento" in dados.model_fields_set:
        _checar_departamento(db, dados.id_departamento)
    for campo, valor in dados.model_dump(exclude_unset=True).items():
        setattr(curso, campo, valor)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe um curso com esse código")
    db.refresh(curso)
    return curso


@router.delete("/cursos/{id_curso}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[pode_escrever])
def excluir_curso(id_curso: int, db: Session = Depends(get_db)):
    curso = _buscar_ou_404(db, Curso, id_curso, "id_curso", "Curso")
    db.delete(curso)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Não é possível excluir: existem matrizes curriculares vinculadas a este curso",
        )


# ========================= Disciplina =========================

@router.get("/disciplinas", response_model=list[DisciplinaRead], dependencies=[pode_ler])
def listar_disciplinas(db: Session = Depends(get_db)):
    return db.scalars(select(Disciplina)).all()


@router.get("/disciplinas/{id_disciplina}", response_model=DisciplinaRead, dependencies=[pode_ler])
def obter_disciplina(id_disciplina: int, db: Session = Depends(get_db)):
    return _buscar_ou_404(db, Disciplina, id_disciplina, "id_disciplina", "Disciplina")


@router.post(
    "/disciplinas",
    response_model=DisciplinaRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[pode_escrever],
)
def criar_disciplina(dados: DisciplinaCreate, db: Session = Depends(get_db)):
    # S5-05: o código é gerado na mesma transação do cadastro. A trava do contador dura
    # até o commit; se algo falhar, o rollback devolve o número também.
    disciplina = Disciplina(codigo=gerar_codigo_disciplina(db), **dados.model_dump())
    db.add(disciplina)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Não foi possível gerar o código da disciplina. Tente de novo")
    db.refresh(disciplina)
    return disciplina


@router.put("/disciplinas/{id_disciplina}", response_model=DisciplinaRead, dependencies=[pode_escrever])
def atualizar_disciplina(id_disciplina: int, dados: DisciplinaUpdate, db: Session = Depends(get_db)):
    disciplina = _buscar_ou_404(db, Disciplina, id_disciplina, "id_disciplina", "Disciplina")
    for campo, valor in dados.model_dump(exclude_unset=True).items():
        setattr(disciplina, campo, valor)
    db.commit()
    db.refresh(disciplina)
    return disciplina

@router.delete("/disciplinas/{id_disciplina}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[pode_escrever])
def excluir_disciplina(id_disciplina: int, db: Session = Depends(get_db)):
    disciplina = _buscar_ou_404(db, Disciplina, id_disciplina, "id_disciplina", "Disciplina")
    db.delete(disciplina)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Não é possível excluir: a disciplina está vinculada a uma matriz curricular ou turma",
        )


# ====================== Matriz Curricular ======================

@router.get("/matrizes", response_model=list[MatrizCurricularRead], dependencies=[pode_ler])
def listar_matrizes(id_curso: int | None = None, db: Session = Depends(get_db)):
    stmt = select(MatrizCurricular)
    if id_curso is not None:
        stmt = stmt.where(MatrizCurricular.id_curso == id_curso)
    return db.scalars(stmt).all()


@router.get("/matrizes/{id_matriz}", response_model=MatrizCurricularRead, dependencies=[pode_ler])
def obter_matriz(id_matriz: int, db: Session = Depends(get_db)):
    return _buscar_ou_404(db, MatrizCurricular, id_matriz, "id_matriz", "Matriz curricular")


@router.post(
    "/matrizes",
    response_model=MatrizCurricularRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[pode_escrever],
)
def criar_matriz(dados: MatrizCurricularCreate, db: Session = Depends(get_db)):
    if db.get(Curso, dados.id_curso) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Curso não encontrado")

    # O MySQL não permite que uma trigger modifique a mesma tabela que a
    # disparou (erro 1442), então essa regra de "só uma matriz ativa por
    # curso" é garantida aqui, não por trigger.
    if dados.ativo:
        db.query(MatrizCurricular).filter(MatrizCurricular.id_curso == dados.id_curso).update(
            {"ativo": False}
        )

    matriz = MatrizCurricular(**dados.model_dump())
    db.add(matriz)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Já existe uma matriz com essa versão para este curso"
        )
    db.refresh(matriz)
    return matriz


@router.put("/matrizes/{id_matriz}", response_model=MatrizCurricularRead, dependencies=[pode_escrever])
def atualizar_matriz(id_matriz: int, dados: MatrizCurricularUpdate, db: Session = Depends(get_db)):
    matriz = _buscar_ou_404(db, MatrizCurricular, id_matriz, "id_matriz", "Matriz curricular")

    dados_novos = dados.model_dump(exclude_unset=True)
    if dados_novos.get("ativo") is True and not matriz.ativo:
        db.query(MatrizCurricular).filter(
            MatrizCurricular.id_curso == matriz.id_curso,
            MatrizCurricular.id_matriz != matriz.id_matriz,
        ).update({"ativo": False})

    for campo, valor in dados_novos.items():
        setattr(matriz, campo, valor)
    db.commit()
    db.refresh(matriz)
    return matriz


@router.delete("/matrizes/{id_matriz}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[pode_escrever])
def excluir_matriz(id_matriz: int, db: Session = Depends(get_db)):
    matriz = _buscar_ou_404(db, MatrizCurricular, id_matriz, "id_matriz", "Matriz curricular")
    db.delete(matriz)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Não é possível excluir: a matriz tem disciplinas vinculadas",
        )


# ================= Disciplinas dentro da Matriz =================

@router.get(
    "/matrizes/{id_matriz}/disciplinas",
    response_model=list[MatrizDisciplinaRead],
    dependencies=[pode_ler],
)
def listar_disciplinas_da_matriz(id_matriz: int, db: Session = Depends(get_db)):
    _buscar_ou_404(db, MatrizCurricular, id_matriz, "id_matriz", "Matriz curricular")
    stmt = select(MatrizDisciplina).where(MatrizDisciplina.id_matriz == id_matriz)
    return db.scalars(stmt).all()


@router.post(
    "/matrizes/{id_matriz}/disciplinas",
    response_model=MatrizDisciplinaRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[pode_escrever],
)
def adicionar_disciplina_na_matriz(id_matriz: int, dados: MatrizDisciplinaCreate, db: Session = Depends(get_db)):
    _buscar_ou_404(db, MatrizCurricular, id_matriz, "id_matriz", "Matriz curricular")
    if db.get(Disciplina, dados.id_disciplina) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Disciplina não encontrada")

    vinculo = MatrizDisciplina(id_matriz=id_matriz, **dados.model_dump())
    db.add(vinculo)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Essa disciplina já está nessa matriz")
    db.refresh(vinculo)
    return vinculo


@router.delete(
    "/matrizes/{id_matriz}/disciplinas/{id_disciplina}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[pode_escrever],
)
def remover_disciplina_da_matriz(id_matriz: int, id_disciplina: int, db: Session = Depends(get_db)):
    vinculo = db.get(MatrizDisciplina, (id_matriz, id_disciplina))
    if vinculo is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Vínculo não encontrado")
    db.delete(vinculo)
    db.commit()


# ============ Professores habilitados na disciplina (S5-08) ============

@router.get(
    "/disciplinas/{id_disciplina}/professores",
    response_model=list[ProfessorHabilitadoRead],
    dependencies=[pode_ler],
)
def listar_professores_da_disciplina(id_disciplina: int, db: Session = Depends(get_db)):
    _buscar_ou_404(db, Disciplina, id_disciplina, "id_disciplina", "Disciplina")
    stmt = (
        select(Professor)
        .join(ProfessorDisciplina, ProfessorDisciplina.id_professor == Professor.id_professor)
        .where(ProfessorDisciplina.id_disciplina == id_disciplina)
        .order_by(Professor.nome_completo)
    )
    return db.scalars(stmt).all()


@router.post(
    "/disciplinas/{id_disciplina}/professores",
    response_model=ProfessorHabilitadoRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[pode_escrever],
)
def habilitar_professor(id_disciplina: int, dados: ProfessorHabilitadoCreate, db: Session = Depends(get_db)):
    _buscar_ou_404(db, Disciplina, id_disciplina, "id_disciplina", "Disciplina")
    professor = db.get(Professor, dados.id_professor)
    if professor is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Professor não encontrado")
    if db.get(ProfessorDisciplina, (dados.id_professor, id_disciplina)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Professor já habilitado nesta disciplina")

    db.add(ProfessorDisciplina(id_professor=dados.id_professor, id_disciplina=id_disciplina))
    try:
        db.commit()
    except IntegrityError:  # corrida entre duas requisições
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Professor já habilitado nesta disciplina")
    return professor


@router.delete(
    "/disciplinas/{id_disciplina}/professores/{id_professor}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[pode_escrever],
)
def remover_professor_habilitado(id_disciplina: int, id_professor: int, db: Session = Depends(get_db)):
    vinculo = db.get(ProfessorDisciplina, (id_professor, id_disciplina))
    if vinculo is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Vínculo não encontrado")
    db.delete(vinculo)
    db.commit()