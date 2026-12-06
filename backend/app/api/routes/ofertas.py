from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_perfis
from app.api.routes.turmas import _encontros_por_turma, _select_turmas
from app.db.session import get_db
from app.models.curriculo import Curso, Departamento
from app.models.oferta import OfertaCurso, PeriodoLetivo
from app.models.pessoas import Professor
from app.models.sala import Sala
from app.models.turma import StatusTurma, Turma
from app.models.usuario import StatusUsuario, Usuario
from app.schemas.oferta import (
    AulaDaGrade,
    BuracoDaGrade,
    ChoqueDaGrade,
    GradeRead,
    OfertaRead,
    OfertaWrite,
    PeriodoRead,
    PeriodoWrite,
    ProfessorDaOferta,
)
from app.services.grade_regras import AulaGrade, achar_buracos, achar_choques, alertas_lotacao

router = APIRouter(tags=["ofertas"])

leitura = Depends(get_current_user)
escrita = Depends(require_perfis("SECRETARIA", "COORDENACAO", "ADMIN"))


# ------------------------------ períodos ------------------------------

def _periodo_read(p: PeriodoLetivo) -> PeriodoRead:
    return PeriodoRead(id=p.id_periodo, codigo=p.codigo, dataInicio=p.data_inicio,
                       dataFim=p.data_fim, atual=p.atual)


@router.get("/periodos", response_model=list[PeriodoRead], dependencies=[leitura])
def listar_periodos(db: Session = Depends(get_db)):
    periodos = db.scalars(select(PeriodoLetivo).order_by(PeriodoLetivo.data_inicio.desc())).all()
    return [_periodo_read(p) for p in periodos]


@router.post("/periodos", response_model=PeriodoRead, status_code=status.HTTP_201_CREATED,
             dependencies=[escrita])
def criar_periodo(dados: PeriodoWrite, db: Session = Depends(get_db)):
    _validar_datas(dados.dataInicio, dados.dataFim)
    if db.scalar(select(PeriodoLetivo.id_periodo).where(PeriodoLetivo.codigo == dados.codigo)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Período letivo já cadastrado")
    if dados.atual:
        # Só um período é o atual.
        db.execute(update(PeriodoLetivo).values(atual=False))
    periodo = PeriodoLetivo(codigo=dados.codigo, data_inicio=dados.dataInicio,
                            data_fim=dados.dataFim, atual=dados.atual)
    db.add(periodo)
    db.commit()
    db.refresh(periodo)
    return _periodo_read(periodo)


def _periodo_ou_404(db: Session, id_periodo: int) -> PeriodoLetivo:
    periodo = db.get(PeriodoLetivo, id_periodo)
    if periodo is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Período letivo não encontrado")
    return periodo


def _validar_datas(inicio, fim) -> None:
    if fim <= inicio:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                            "A data final deve ser posterior à data inicial.")


@router.get("/periodos/{id_periodo}", response_model=PeriodoRead, dependencies=[leitura])
def obter_periodo(id_periodo: int, db: Session = Depends(get_db)):
    return _periodo_read(_periodo_ou_404(db, id_periodo))


@router.put("/periodos/{id_periodo}", response_model=PeriodoRead, dependencies=[escrita])
def editar_periodo(id_periodo: int, dados: PeriodoWrite, db: Session = Depends(get_db)):
    periodo = _periodo_ou_404(db, id_periodo)
    _validar_datas(dados.dataInicio, dados.dataFim)
    outro = db.scalar(select(PeriodoLetivo.id_periodo).where(
        PeriodoLetivo.codigo == dados.codigo, PeriodoLetivo.id_periodo != id_periodo))
    if outro is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Período letivo já cadastrado")
    if dados.codigo != periodo.codigo:
        # turma.semestre_letivo guarda o mesmo texto do código: trocar deixaria as matérias soltas.
        materias = db.scalar(select(func.count()).select_from(Turma)
                             .where(Turma.semestre_letivo == periodo.codigo))
        if materias:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                f"Não é possível trocar o código: há {materias} matéria(s) neste período.")
    if dados.atual:
        db.execute(update(PeriodoLetivo).where(PeriodoLetivo.id_periodo != id_periodo).values(atual=False))
    periodo.codigo = dados.codigo
    periodo.data_inicio = dados.dataInicio
    periodo.data_fim = dados.dataFim
    periodo.atual = dados.atual
    db.commit()
    db.refresh(periodo)
    return _periodo_read(periodo)


@router.delete("/periodos/{id_periodo}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[escrita])
def excluir_periodo(id_periodo: int, db: Session = Depends(get_db)):
    periodo = _periodo_ou_404(db, id_periodo)
    ofertas = db.scalar(select(func.count()).select_from(OfertaCurso).where(OfertaCurso.id_periodo == id_periodo))
    materias = db.scalar(select(func.count()).select_from(Turma).where(Turma.semestre_letivo == periodo.codigo))
    if ofertas or materias:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Não é possível excluir: o período tem {ofertas} oferta(s) e {materias} matéria(s).")
    db.delete(periodo)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ------------------------------- ofertas -------------------------------

def _oferta_ou_404(db: Session, id_oferta: int) -> OfertaCurso:
    oferta = db.get(OfertaCurso, id_oferta)
    if oferta is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Oferta não encontrada")
    return oferta


def _oferta_read(oferta: OfertaCurso, total: int) -> OfertaRead:
    return OfertaRead(
        id=oferta.id_oferta,
        idCurso=oferta.id_curso,
        cursoCodigo=oferta.curso.codigo,
        cursoNome=oferta.curso.nome,
        idPeriodo=oferta.id_periodo,
        periodo=oferta.periodo.codigo,
        totalMaterias=total,
    )


def _total_materias(db: Session, ids: list[int]) -> dict[int, int]:
    if not ids:
        return {}
    linhas = db.execute(
        select(Turma.id_oferta, func.count())
        .where(Turma.id_oferta.in_(ids), Turma.status != StatusTurma.cancelada)
        .group_by(Turma.id_oferta)
    ).all()
    return {i: n for i, n in linhas}


@router.get("/ofertas", response_model=list[OfertaRead], dependencies=[leitura])
def listar_ofertas(
    id_curso: int | None = Query(default=None, alias="idCurso"),
    id_periodo: int | None = Query(default=None, alias="idPeriodo"),
    db: Session = Depends(get_db),
):
    stmt = select(OfertaCurso).order_by(OfertaCurso.id_oferta.desc())
    if id_curso is not None:
        stmt = stmt.where(OfertaCurso.id_curso == id_curso)
    if id_periodo is not None:
        stmt = stmt.where(OfertaCurso.id_periodo == id_periodo)
    ofertas = db.scalars(stmt).unique().all()
    totais = _total_materias(db, [o.id_oferta for o in ofertas])
    return [_oferta_read(o, totais.get(o.id_oferta, 0)) for o in ofertas]


@router.get("/ofertas/{id_oferta}", response_model=OfertaRead, dependencies=[leitura])
def obter_oferta(id_oferta: int, db: Session = Depends(get_db)):
    oferta = _oferta_ou_404(db, id_oferta)
    return _oferta_read(oferta, _total_materias(db, [id_oferta]).get(id_oferta, 0))


@router.post("/ofertas", response_model=OfertaRead, status_code=status.HTTP_201_CREATED,
             dependencies=[escrita])
def criar_oferta(dados: OfertaWrite, db: Session = Depends(get_db)):
    if db.get(Curso, dados.idCurso) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Curso não encontrado")
    if db.get(PeriodoLetivo, dados.idPeriodo) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Período letivo não encontrado")
    oferta = OfertaCurso(id_curso=dados.idCurso, id_periodo=dados.idPeriodo)
    db.add(oferta)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Esse curso já tem oferta neste período")
    db.refresh(oferta)
    return _oferta_read(oferta, 0)


@router.delete("/ofertas/{id_oferta}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[escrita])
def excluir_oferta(id_oferta: int, db: Session = Depends(get_db)):
    oferta = _oferta_ou_404(db, id_oferta)
    materias = db.scalar(select(func.count()).select_from(Turma).where(Turma.id_oferta == id_oferta))
    if materias:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Não é possível excluir: a oferta tem {materias} matéria(s). Cancele ou mude as matérias antes.")
    db.delete(oferta)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/ofertas/{id_oferta}/professores", response_model=list[ProfessorDaOferta],
            dependencies=[leitura])
def professores_da_oferta(
    id_oferta: int,
    incluir_outros: bool = Query(
        default=False, alias="incluirOutros",
        description="Também lista docentes de outros departamentos.",
    ),
    db: Session = Depends(get_db),
):
    """Professores para escolher como responsável: os do departamento do curso e,
    se pedido, os de outros departamentos. Só contas ativas."""
    oferta = _oferta_ou_404(db, id_oferta)
    id_depto = oferta.curso.id_departamento
    linhas = db.execute(
        select(Professor, Departamento.sigla)
        .join(Usuario, Usuario.id_usuario == Professor.id_usuario)
        .outerjoin(Departamento, Departamento.id_departamento == Professor.id_departamento)
        .where(Usuario.status == StatusUsuario.ativo)
        .order_by(Professor.nome_completo)
    ).unique().all()
    resultado = []
    for professor, sigla in linhas:
        do_depto = None if id_depto is None else professor.id_departamento == id_depto
        if do_depto is False and not incluir_outros:
            continue
        resultado.append(ProfessorDaOferta(
            idProfessor=professor.id_professor,
            nome=professor.nome_completo,
            matriculaFuncional=professor.matricula_funcional,
            titulacao=professor.titulacao,
            idDepartamento=professor.id_departamento,
            departamento=sigla,
            doDepartamento=do_depto,
        ))
    # Os do departamento primeiro; a ordem por nome já veio da consulta.
    resultado.sort(key=lambda p: 0 if p.doDepartamento else 1)
    return resultado


# ------------------------------- grade -------------------------------

@router.get("/ofertas/{id_oferta}/grade", response_model=GradeRead, dependencies=[leitura])
def grade_da_oferta(id_oferta: int, db: Session = Depends(get_db)):
    """Grade semanal montada sozinha a partir das matérias cadastradas na oferta.

    Devolve as aulas (um item por encontro), os choques de horário entre matérias
    do mesmo semestre do curso e turma, os buracos (intervalos livres de 1 h ou
    mais) e os avisos de lotação. Matérias canceladas ficam de fora.
    """
    oferta = _oferta_ou_404(db, id_oferta)
    linhas = db.execute(
        _select_turmas()
        .where(Turma.id_oferta == id_oferta, Turma.status != StatusTurma.cancelada)
        .order_by(Turma.semestre_curso, Turma.identificador, Turma.codigo_turma)
    ).all()
    encontros = _encontros_por_turma(db, [linha.id_turma for linha in linhas])
    ids_salas = {e.idSala for lista in encontros.values() for e in lista}
    capacidades = {}
    if ids_salas:
        capacidades = {
            codigo: capacidade
            for codigo, capacidade in db.execute(
                select(Sala.codigo, Sala.capacidade).where(Sala.id_sala.in_(list(ids_salas)))
            ).all()
        }

    aulas_grade: list[AulaGrade] = []
    aulas: list[AulaDaGrade] = []
    for linha in linhas:
        natureza = linha.natureza.value if linha.natureza else None
        for e in encontros[linha.id_turma]:
            aulas_grade.append(AulaGrade(
                id_turma=linha.id_turma, codigo=linha.codigo_turma, disciplina=linha.disciplina_nome,
                natureza=natureza, semestre_curso=linha.semestre_curso,
                identificador=linha.identificador, status=linha.status.value,
                dia_semana=e.diaSemana, inicio=e.horarioInicio, fim=e.horarioFim,
                sala=e.sala, professor=linha.professor_nome,
            ))
            aulas.append(AulaDaGrade(
                idTurma=linha.id_turma, codigo=linha.codigo_turma, disciplina=linha.disciplina_nome,
                natureza=natureza, semestreCurso=linha.semestre_curso,
                identificador=linha.identificador, status=linha.status.value,
                professor=linha.professor_nome, sala=e.sala, diaSemana=e.diaSemana,
                diaSemanaNumero=e.diaSemanaNumero, horarioInicio=e.horarioInicio,
                horarioFim=e.horarioFim, vagas=linha.vagas_totais,
                vagasOcupadas=int(linha.ocupadas),
                alertas=alertas_lotacao(
                    linha.vagas_totais, int(linha.ocupadas), {e.sala: capacidades.get(e.sala, 10**9)}
                ),
            ))

    aulas.sort(key=lambda a: (a.semestreCurso if a.semestreCurso is not None else 10**6,
                              a.identificador or "", a.diaSemanaNumero, a.horarioInicio))
    choques = achar_choques(aulas_grade)
    buracos = achar_buracos(aulas_grade)

    alertas = [c.mensagem for c in choques]
    for b in buracos:
        grupo = f"{b.semestre_curso}º semestre" if b.semestre_curso is not None else "grupo sem semestre"
        if b.identificador:
            grupo += f", turma {b.identificador}"
        alertas.append(
            f"Buraco na grade ({grupo}): {b.dia_semana} sem aula das {b.inicio} às {b.fim} "
            f"({b.minutos // 60}h{b.minutos % 60:02d})."
        )
    vistos = set()
    for a in aulas:
        for texto in a.alertas:
            if (a.idTurma, texto) not in vistos:
                vistos.add((a.idTurma, texto))
                alertas.append(f"{a.disciplina} ({a.codigo}): {texto}")

    return GradeRead(
        idOferta=id_oferta,
        idCurso=oferta.id_curso,
        cursoNome=oferta.curso.nome,
        periodo=oferta.periodo.codigo,
        aulas=aulas,
        choques=[
            ChoqueDaGrade(
                semestreCurso=c.a.semestre_curso, identificador=c.a.identificador,
                diaSemana=c.dia_semana, horarioInicio=c.inicio, horarioFim=c.fim,
                bloqueia=c.bloqueia, materias=[c.a.codigo, c.b.codigo], mensagem=c.mensagem,
            )
            for c in choques
        ],
        buracos=[
            BuracoDaGrade(
                semestreCurso=b.semestre_curso, identificador=b.identificador, diaSemana=b.dia_semana,
                horarioInicio=b.inicio, horarioFim=b.fim, minutos=b.minutos,
            )
            for b in buracos
        ],
        alertas=alertas,
    )
