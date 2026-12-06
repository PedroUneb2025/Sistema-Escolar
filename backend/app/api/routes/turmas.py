from dataclasses import dataclass, field
from datetime import time

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_perfis
from app.db.session import get_db
from app.models.curriculo import Disciplina
from app.models.oferta import OfertaCurso
from app.models.pessoas import Professor
from app.models.professor_disciplina import ProfessorDisciplina
from app.models.sala import Sala
from app.models.turma import (
    DiaSemana,
    MatriculaTurma,
    NaturezaTurma,
    SituacaoMatricula,
    StatusTurma,
    Turma,
    TurmaHorario,
)
from app.models.usuario import StatusUsuario, Usuario
from app.schemas.turma import (
    EncontroRead,
    EncontroWrite,
    EncontrosAdd,
    StatusUpdate,
    TurmaRead,
    TurmaWrite,
    VagasRead,
)
from app.services.grade_regras import AulaGrade, alertas_lotacao, validar_grade
from app.services.turma_regras import (
    DIA_CODIGO_PARA_EXTENSO,
    DIA_EXTENSO_PARA_CODIGO,
    DIAS_SEMANA,
    Agenda,
    Encontro,
    RegraTurmaError,
    calcular_vagas,
    hora_para_minutos,
    normalizar_status,
    validar_abertura,
    validar_conflito_encontros,
    validar_exclusao,
    validar_horario,
    validar_natureza,
    validar_transicao,
    validar_vagas,
)

router = APIRouter(prefix="/turmas", tags=["turmas"])

# Leitura: qualquer usuário logado. Escrita: só quem administra turmas.
leitura = Depends(get_current_user)
escrita = Depends(require_perfis("SECRETARIA", "COORDENACAO", "ADMIN"))

# Quem não tem nenhum destes perfis (o aluno na matrícula online) só enxerga turma aberta.
PERFIS_QUE_VEEM_TUDO = {"SECRETARIA", "COORDENACAO", "ADMIN", "PROFESSOR"}
STATUS_COM_AULA = ("aberta", "em andamento")


def _http(erro: RegraTurmaError) -> HTTPException:
    return HTTPException(erro.status_code, erro.detail)


def _para_time(valor: str) -> time:
    minutos = hora_para_minutos(valor)
    return time(minutos // 60, minutos % 60)


def _hhmm(valor: time) -> str:
    return valor.strftime("%H:%M")


# ----------------------------- consultas -----------------------------

def _select_turmas():
    """Turma + nomes + vagas ocupadas, numa única consulta agrupada.

    Só a situação 'matriculado' ocupa vaga (mesma condição de matriculas.py).
    Os encontros vêm numa segunda consulta (_encontros_por_turma).
    """
    ocupadas = (
        select(MatriculaTurma.id_turma.label("id_turma"), func.count().label("ocupadas"))
        .where(MatriculaTurma.situacao == SituacaoMatricula.matriculado)
        .group_by(MatriculaTurma.id_turma)
        .subquery()
    )
    return (
        select(
            Turma.id_turma,
            Turma.codigo_turma,
            Turma.semestre_letivo,
            Turma.vagas_totais,
            Turma.status,
            Turma.id_disciplina,
            Turma.id_professor,
            Turma.id_oferta,
            Turma.semestre_curso,
            Turma.identificador,
            Turma.natureza,
            Disciplina.nome.label("disciplina_nome"),
            Disciplina.carga_horaria.label("carga_horaria"),
            Professor.nome_completo.label("professor_nome"),
            func.coalesce(ocupadas.c.ocupadas, 0).label("ocupadas"),
        )
        .join(Disciplina, Disciplina.id_disciplina == Turma.id_disciplina)
        .join(Professor, Professor.id_professor == Turma.id_professor)
        .outerjoin(ocupadas, ocupadas.c.id_turma == Turma.id_turma)
    )


def _encontro_read(linha) -> EncontroRead:
    extenso = DIA_CODIGO_PARA_EXTENSO[linha.dia_semana.value]
    return EncontroRead(
        id=linha.id_turma_horario,
        diaSemana=extenso,
        diaSemanaNumero=DIAS_SEMANA.index(extenso) + 1,
        horarioInicio=_hhmm(linha.hora_inicio),
        horarioFim=_hhmm(linha.hora_fim),
        idSala=linha.id_sala,
        sala=linha.sala_codigo,
    )


def _encontros_por_turma(db: Session, ids: list[int]) -> dict[int, list[EncontroRead]]:
    """Encontros de várias turmas de uma vez (evita uma consulta por turma)."""
    resultado: dict[int, list[EncontroRead]] = {i: [] for i in ids}
    if not ids:
        return resultado
    linhas = db.execute(
        select(
            TurmaHorario.id_turma_horario,
            TurmaHorario.id_turma,
            TurmaHorario.id_sala,
            TurmaHorario.dia_semana,
            TurmaHorario.hora_inicio,
            TurmaHorario.hora_fim,
            Sala.codigo.label("sala_codigo"),
        )
        .join(Sala, Sala.id_sala == TurmaHorario.id_sala)
        .where(TurmaHorario.id_turma.in_(ids))
        .order_by(TurmaHorario.id_turma_horario)
    ).all()
    for linha in linhas:
        resultado[linha.id_turma].append(_encontro_read(linha))
    return resultado


def _para_read(linha, encontros: list[EncontroRead], alertas: list[str] | None = None) -> TurmaRead:
    primeiro = encontros[0] if encontros else None
    return TurmaRead(
        id=str(linha.id_turma),
        codigo=linha.codigo_turma,
        disciplina=linha.disciplina_nome,
        professor=linha.professor_nome,
        semestre=linha.semestre_letivo,
        diaSemana=primeiro.diaSemana if primeiro else None,
        horarioInicio=primeiro.horarioInicio if primeiro else None,
        horarioFim=primeiro.horarioFim if primeiro else None,
        sala=primeiro.sala if primeiro else None,
        vagas=linha.vagas_totais,
        vagasOcupadas=int(linha.ocupadas),
        status=linha.status.value,
        idDisciplina=linha.id_disciplina,
        idProfessor=linha.id_professor,
        idSala=primeiro.idSala if primeiro else None,
        idOferta=linha.id_oferta,
        semestreCurso=linha.semestre_curso,
        identificador=linha.identificador,
        natureza=linha.natureza.value if linha.natureza else None,
        cargaHoraria=linha.carga_horaria,
        encontros=encontros,
        alertas=alertas or [],
    )


def _linha_ou_404(db: Session, id_turma: int):
    linha = db.execute(_select_turmas().where(Turma.id_turma == id_turma)).first()
    if linha is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Turma não encontrada")
    return linha


def _resposta(db: Session, id_turma: int, alertas: list[str] | None = None) -> TurmaRead:
    linha = _linha_ou_404(db, id_turma)
    return _para_read(linha, _encontros_por_turma(db, [id_turma])[id_turma], alertas)


def _matriculados(db: Session, id_turma: int) -> int:
    return db.scalar(
        select(func.count())
        .select_from(MatriculaTurma)
        .where(
            MatriculaTurma.id_turma == id_turma,
            MatriculaTurma.situacao == SituacaoMatricula.matriculado,
        )
    )


def _turma_ou_404(db: Session, id_turma: int) -> Turma:
    turma = db.get(Turma, id_turma)
    if turma is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Turma não encontrada")
    return turma


def _encontros_write(turma: Turma) -> list[EncontroWrite]:
    return [
        EncontroWrite(
            diaSemana=DIA_CODIGO_PARA_EXTENSO[e.dia_semana.value],
            horarioInicio=_hhmm(e.hora_inicio),
            horarioFim=_hhmm(e.hora_fim),
            idSala=e.id_sala,
        )
        for e in turma.encontros
    ]


# --------------------------- validação e plano ---------------------------

@dataclass
class _Plano:
    """Resultado da validação: tudo o que a rota precisa para gravar."""

    semestre: str
    status: str
    natureza: NaturezaTurma | None
    encontros: list[EncontroWrite]
    alertas: list[str] = field(default_factory=list)


def _encontros_do_corpo(dados: TurmaWrite) -> tuple[list[EncontroWrite] | None, bool]:
    """(encontros informados, veio_no_formato_antigo). None = o corpo não fala de horário."""
    if dados.encontros is not None:
        return list(dados.encontros), False
    legado = (dados.diaSemana, dados.horarioInicio, dados.horarioFim, dados.idSala)
    if all(v is None for v in legado):
        return None, False
    if any(v is None for v in legado):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Informe diaSemana, horarioInicio, horarioFim e idSala juntos (ou use a lista encontros).",
        )
    return [EncontroWrite(
        diaSemana=dados.diaSemana, horarioInicio=dados.horarioInicio,
        horarioFim=dados.horarioFim, idSala=dados.idSala,
    )], True


def _agendas_em_conflito(
    db: Session, semestre: str, id_professor: int, encontros: list[EncontroWrite], ignorar_id: int | None
) -> list[Agenda]:
    """Aulas de OUTRAS turmas do período que pisam num dos encontros (mesma sala ou professor).

    Não filtra por curso nem departamento: sala e professor são recursos de todos.
    """
    condicoes = []
    for e in encontros:
        condicoes.append(and_(
            TurmaHorario.dia_semana == DiaSemana(DIA_EXTENSO_PARA_CODIGO[e.diaSemana]),
            TurmaHorario.hora_inicio < _para_time(e.horarioFim),
            TurmaHorario.hora_fim > _para_time(e.horarioInicio),
            or_(TurmaHorario.id_sala == e.idSala, Turma.id_professor == id_professor),
        ))
    if not condicoes:
        return []
    stmt = (
        select(
            Turma.id_turma,
            Turma.codigo_turma,
            Turma.semestre_letivo,
            Turma.id_professor,
            Turma.status,
            TurmaHorario.dia_semana,
            TurmaHorario.hora_inicio,
            TurmaHorario.hora_fim,
            TurmaHorario.id_sala,
            Sala.codigo.label("sala_codigo"),
            Professor.nome_completo.label("professor_nome"),
            Disciplina.nome.label("disciplina_nome"),
        )
        .select_from(TurmaHorario)
        .join(Turma, Turma.id_turma == TurmaHorario.id_turma)
        .join(Sala, Sala.id_sala == TurmaHorario.id_sala)
        .join(Professor, Professor.id_professor == Turma.id_professor)
        .join(Disciplina, Disciplina.id_disciplina == Turma.id_disciplina)
        .where(
            Turma.semestre_letivo == semestre,
            Turma.status != StatusTurma.cancelada,
            or_(*condicoes),
        )
        .order_by(Turma.id_turma, TurmaHorario.id_turma_horario)
    )
    if ignorar_id is not None:
        stmt = stmt.where(Turma.id_turma != ignorar_id)
    return [
        Agenda(
            codigo=r.codigo_turma,
            semestre=r.semestre_letivo,
            dia_semana=DIA_CODIGO_PARA_EXTENSO[r.dia_semana.value],
            inicio=_hhmm(r.hora_inicio),
            fim=_hhmm(r.hora_fim),
            id_sala=r.id_sala,
            id_professor=r.id_professor,
            sala=r.sala_codigo,
            professor=r.professor_nome,
            status=r.status.value,
            id_turma=r.id_turma,
            disciplina=r.disciplina_nome,
        )
        for r in db.execute(stmt).all()
    ]


def _aulas_da_oferta(db: Session, id_oferta: int, ignorar_id: int | None) -> list[AulaGrade]:
    """Encontros das OUTRAS matérias da mesma oferta (para o choque da grade)."""
    stmt = (
        select(
            Turma.id_turma,
            Turma.codigo_turma,
            Turma.natureza,
            Turma.semestre_curso,
            Turma.identificador,
            Turma.status,
            TurmaHorario.dia_semana,
            TurmaHorario.hora_inicio,
            TurmaHorario.hora_fim,
            Disciplina.nome.label("disciplina_nome"),
        )
        .select_from(TurmaHorario)
        .join(Turma, Turma.id_turma == TurmaHorario.id_turma)
        .join(Disciplina, Disciplina.id_disciplina == Turma.id_disciplina)
        .where(Turma.id_oferta == id_oferta, Turma.status != StatusTurma.cancelada)
    )
    if ignorar_id is not None:
        stmt = stmt.where(Turma.id_turma != ignorar_id)
    return [
        AulaGrade(
            id_turma=r.id_turma,
            codigo=r.codigo_turma,
            disciplina=r.disciplina_nome,
            natureza=r.natureza.value if r.natureza else None,
            semestre_curso=r.semestre_curso,
            identificador=r.identificador,
            status=r.status.value,
            dia_semana=DIA_CODIGO_PARA_EXTENSO[r.dia_semana.value],
            inicio=_hhmm(r.hora_inicio),
            fim=_hhmm(r.hora_fim),
        )
        for r in db.execute(stmt).all()
    ]


def _planejar(db: Session, dados: TurmaWrite, atual: Turma | None) -> _Plano:
    """Valida o corpo de criação/edição e devolve o que gravar (ou levanta o erro HTTP)."""
    id_atual = atual.id_turma if atual is not None else None
    try:
        # ----- status -----
        if dados.status is not None:
            novo_status = normalizar_status(dados.status)
        elif atual is not None:
            novo_status = atual.status.value
        else:
            novo_status = "planejada" if dados.idOferta is not None else "aberta"
        if atual is None and novo_status == "encerrada":
            raise RegraTurmaError("Uma matéria nova não pode nascer encerrada.", 422)
        if atual is not None and novo_status != atual.status.value:
            if novo_status == "encerrada":
                raise RegraTurmaError(
                    "Para encerrar a turma use POST /turmas/{id}/encerrar: "
                    "é ele que apura a situação de cada aluno.", 409)
            validar_transicao(atual.status.value, novo_status)

        validar_natureza(dados.natureza)
    except RegraTurmaError as e:
        raise _http(e)

    # ----- disciplina, professor -----
    if db.get(Disciplina, dados.idDisciplina) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Disciplina não encontrada")
    professor = db.get(Professor, dados.idProfessor)
    if professor is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Professor não encontrado")
    # Professor inativo não é alocado a turma. Na edição, manter o professor que a
    # turma já tem continua permitido (senão nem dava para ajustar vagas ou horário).
    id_professor_atual = atual.id_professor if atual is not None else None
    if professor.usuario.status != StatusUsuario.ativo and dados.idProfessor != id_professor_atual:
        raise HTTPException(status.HTTP_409_CONFLICT, "Professor inativo não pode ser alocado a uma turma")

    # ----- oferta e semestre -----
    if dados.idOferta is not None:
        oferta = db.get(OfertaCurso, dados.idOferta)
        if oferta is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Oferta não encontrada")
        semestre = oferta.periodo.codigo
        if dados.semestre and dados.semestre != semestre:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                f"O semestre {dados.semestre} não bate com o período da oferta ({semestre}).",
            )
        if dados.natureza is None:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "Informe a natureza da matéria (obrigatoria ou optativa).",
            )
        if dados.semestreCurso is None:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY, "Informe o semestre do curso (semestreCurso)."
            )
    else:
        semestre = dados.semestre or (atual.semestre_letivo if atual is not None else None)
        if not semestre:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Informe o semestre.")

    # ----- encontros -----
    informados, formato_antigo = _encontros_do_corpo(dados)
    if informados is None:
        encontros = _encontros_write(atual) if atual is not None else []
    elif formato_antigo and atual is not None:
        # O contrato antigo só conhece um encontro: edita o primeiro e preserva os outros.
        encontros = [*informados, *_encontros_write(atual)[1:]]
    else:
        encontros = informados

    try:
        for e in encontros:
            if e.diaSemana not in DIAS_SEMANA:
                raise RegraTurmaError(f"Dia da semana inválido: {e.diaSemana}.", 422)
            validar_horario(e.horarioInicio, e.horarioFim)
        if novo_status in STATUS_COM_AULA:
            validar_abertura(
                dados.idProfessor,
                [Encontro(e.diaSemana, e.horarioInicio, e.horarioFim, e.idSala) for e in encontros],
            )
    except RegraTurmaError as e:
        raise _http(e)

    ids_salas = {e.idSala for e in encontros}
    salas = {
        s.id_sala: s
        for s in db.scalars(select(Sala).where(Sala.id_sala.in_(list(ids_salas)))).all()
    } if ids_salas else {}
    if ids_salas - set(salas):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Sala não encontrada")

    # ----- vagas, conflitos, grade, lotação -----
    nome_disciplina = db.get(Disciplina, dados.idDisciplina).nome
    alertas: list[str] = []
    # S5-08: professor fora da lista de habilitados da disciplina só gera aviso (não bloqueia).
    # Disciplina sem nenhum habilitado cadastrado (catálogo antigo) não avisa.
    habilitados = set(db.scalars(
        select(ProfessorDisciplina.id_professor).where(ProfessorDisciplina.id_disciplina == dados.idDisciplina)
    ).all())
    if habilitados and dados.idProfessor not in habilitados:
        alertas.append(
            f"O professor {professor.nome_completo} não está habilitado na disciplina {nome_disciplina}."
        )
    try:
        validar_vagas(dados.vagas, _matriculados(db, id_atual) if id_atual is not None else 0)
        if novo_status != "cancelada" and encontros:
            novos = [
                Agenda(
                    codigo=dados.codigo, semestre=semestre, dia_semana=e.diaSemana,
                    inicio=e.horarioInicio, fim=e.horarioFim, id_sala=e.idSala,
                    id_professor=dados.idProfessor, sala=salas[e.idSala].codigo,
                    professor=professor.nome_completo, status=novo_status,
                    id_turma=id_atual, disciplina=nome_disciplina,
                )
                for e in encontros
            ]
            validar_conflito_encontros(
                novos, _agendas_em_conflito(db, semestre, dados.idProfessor, encontros, id_atual)
            )
            if dados.idOferta is not None:
                aulas_novas = [
                    AulaGrade(
                        id_turma=id_atual, codigo=dados.codigo, disciplina=nome_disciplina,
                        natureza=dados.natureza, semestre_curso=dados.semestreCurso,
                        identificador=dados.identificador or None, status=novo_status,
                        dia_semana=e.diaSemana, inicio=e.horarioInicio, fim=e.horarioFim,
                    )
                    for e in encontros
                ]
                alertas.extend(validar_grade(aulas_novas, _aulas_da_oferta(db, dados.idOferta, id_atual)))
            alertas.extend(alertas_lotacao(dados.vagas, salas={s.codigo: s.capacidade for s in salas.values()}))
    except RegraTurmaError as e:
        raise _http(e)

    return _Plano(
        semestre=semestre,
        status=novo_status,
        natureza=NaturezaTurma(dados.natureza) if dados.natureza else None,
        encontros=encontros,
        alertas=alertas,
    )


def _novos_horarios(encontros: list[EncontroWrite]) -> list[TurmaHorario]:
    return [
        TurmaHorario(
            id_sala=e.idSala,
            dia_semana=DiaSemana(DIA_EXTENSO_PARA_CODIGO[e.diaSemana]),
            hora_inicio=_para_time(e.horarioInicio),
            hora_fim=_para_time(e.horarioFim),
        )
        for e in encontros
    ]


def _aplicar(turma: Turma, dados: TurmaWrite, plano: _Plano, trocar_encontros: bool) -> None:
    turma.id_disciplina = dados.idDisciplina
    turma.id_professor = dados.idProfessor
    turma.id_oferta = dados.idOferta
    turma.semestre_letivo = plano.semestre
    turma.semestre_curso = dados.semestreCurso
    turma.codigo_turma = dados.codigo
    turma.identificador = dados.identificador or None
    turma.natureza = plano.natureza
    turma.vagas_totais = dados.vagas
    turma.status = StatusTurma(plano.status)
    if trocar_encontros:
        turma.encontros = _novos_horarios(plano.encontros)


# ------------------------------- rotas -------------------------------

@router.get("", response_model=list[TurmaRead])
def listar_turmas(
    semestre: str | None = None,
    status_turma: str | None = Query(default=None, alias="status"),
    busca: str | None = Query(default=None, description="Código da turma ou nome da disciplina"),
    id_oferta: int | None = Query(default=None, alias="idOferta"),
    para_matricula: bool = Query(
        default=False, alias="paraMatricula",
        description="Só as abertas, que é o que a matrícula online lista.",
    ),
    limite: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    usuario: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = _select_turmas().order_by(Turma.semestre_letivo.desc(), Turma.codigo_turma).limit(limite).offset(offset)
    if semestre:
        stmt = stmt.where(Turma.semestre_letivo == semestre)
    # O aluno (matrícula online) só vê o que está aberto para matrícula, seja qual for o filtro.
    so_abertas = para_matricula or not (set(usuario.nomes_perfis) & PERFIS_QUE_VEEM_TUDO)
    if so_abertas:
        stmt = stmt.where(Turma.status == StatusTurma.aberta)
    elif status_turma:
        try:
            filtro = normalizar_status(status_turma)
        except RegraTurmaError as e:
            raise _http(e)
        stmt = stmt.where(Turma.status == StatusTurma(filtro))
    if id_oferta is not None:
        stmt = stmt.where(Turma.id_oferta == id_oferta)
    if busca:
        padrao = f"%{busca}%"
        stmt = stmt.where(or_(Turma.codigo_turma.ilike(padrao), Disciplina.nome.ilike(padrao)))
    linhas = db.execute(stmt).all()
    encontros = _encontros_por_turma(db, [linha.id_turma for linha in linhas])
    return [_para_read(linha, encontros[linha.id_turma]) for linha in linhas]


@router.get("/{id_turma}", response_model=TurmaRead, dependencies=[leitura])
def obter_turma(id_turma: int, db: Session = Depends(get_db)):
    return _resposta(db, id_turma)


@router.get("/{id_turma}/vagas", response_model=VagasRead, dependencies=[leitura])
def vagas_da_turma(id_turma: int, db: Session = Depends(get_db)):
    """Vagas em tempo real. Só 'matriculado' ocupa vaga (igual à matrícula e ao DBA)."""
    linha = _linha_ou_404(db, id_turma)
    return calcular_vagas(linha.vagas_totais, int(linha.ocupadas))


@router.post("", response_model=TurmaRead, status_code=status.HTTP_201_CREATED, dependencies=[escrita])
def criar_turma(dados: TurmaWrite, db: Session = Depends(get_db)):
    plano = _planejar(db, dados, atual=None)
    turma = Turma()
    _aplicar(turma, dados, plano, trocar_encontros=True)
    db.add(turma)
    db.commit()
    return _resposta(db, turma.id_turma, plano.alertas)


@router.put("/{id_turma}", response_model=TurmaRead, dependencies=[escrita])
def editar_turma(id_turma: int, dados: TurmaWrite, db: Session = Depends(get_db)):
    turma = _turma_ou_404(db, id_turma)
    plano = _planejar(db, dados, atual=turma)
    informados, _ = _encontros_do_corpo(dados)
    _aplicar(turma, dados, plano, trocar_encontros=informados is not None)
    db.commit()
    return _resposta(db, id_turma, plano.alertas)


@router.patch("/{id_turma}/status", response_model=TurmaRead, dependencies=[escrita])
def mudar_status(id_turma: int, corpo: StatusUpdate, db: Session = Depends(get_db)):
    """Abrir para matrícula, iniciar, cancelar... respeitando as transições permitidas.

    planejada -> aberta -> em andamento -> encerrada; cancelada vale de qualquer uma.
    Só abre com professor, horário e sala. Encerrar é POST /turmas/{id}/encerrar.
    """
    turma = _turma_ou_404(db, id_turma)
    try:
        novo = normalizar_status(corpo.status)
        if novo == "encerrada":
            raise RegraTurmaError(
                "Para encerrar a turma use POST /turmas/{id}/encerrar: "
                "é ele que apura a situação de cada aluno.", 409)
        validar_transicao(turma.status.value, novo)
        if novo == "aberta":
            validar_abertura(
                turma.id_professor,
                [
                    Encontro(
                        DIA_CODIGO_PARA_EXTENSO[e.dia_semana.value],
                        _hhmm(e.hora_inicio), _hhmm(e.hora_fim), e.id_sala,
                    )
                    for e in turma.encontros
                ],
            )
    except RegraTurmaError as e:
        raise _http(e)
    turma.status = StatusTurma(novo)
    db.commit()
    return _resposta(db, id_turma)


def _dados_atuais(turma: Turma, encontros: list[EncontroWrite]) -> TurmaWrite:
    """TurmaWrite equivalente ao estado atual da turma, com a lista de encontros dada."""
    return TurmaWrite(
        codigo=turma.codigo_turma,
        idDisciplina=turma.id_disciplina,
        idProfessor=turma.id_professor,
        vagas=turma.vagas_totais,
        semestre=turma.semestre_letivo,
        status=turma.status.value,
        idOferta=turma.id_oferta,
        semestreCurso=turma.semestre_curso,
        identificador=turma.identificador,
        natureza=turma.natureza.value if turma.natureza else None,
        encontros=encontros,
    )


@router.post("/{id_turma}/encontros", response_model=TurmaRead, status_code=status.HTTP_201_CREATED,
             dependencies=[escrita])
def adicionar_encontros(id_turma: int, corpo: EncontrosAdd, db: Session = Depends(get_db)):
    """Acrescenta um ou mais encontros semanais (dia, início, fim, sala) à matéria."""
    turma = _turma_ou_404(db, id_turma)
    dados = _dados_atuais(turma, [*_encontros_write(turma), *corpo.encontros])
    plano = _planejar(db, dados, atual=turma)
    # Só acrescenta: os encontros que já existem seguem com o mesmo id.
    turma.encontros.extend(_novos_horarios(list(corpo.encontros)))
    db.commit()
    return _resposta(db, id_turma, plano.alertas)


@router.delete("/{id_turma}/encontros/{id_encontro}", response_model=TurmaRead, dependencies=[escrita])
def remover_encontro(id_turma: int, id_encontro: int, db: Session = Depends(get_db)):
    turma = _turma_ou_404(db, id_turma)
    restantes = [e for e in turma.encontros if e.id_turma_horario != id_encontro]
    if len(restantes) == len(turma.encontros):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Encontro não encontrado nesta turma")
    if turma.status.value in STATUS_COM_AULA and not restantes:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Não é possível remover o único encontro de uma matéria aberta ou em andamento.",
        )
    turma.encontros = restantes
    db.commit()
    return _resposta(db, id_turma)


@router.delete("/{id_turma}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[escrita])
def excluir_turma(id_turma: int, db: Session = Depends(get_db)):
    turma = _turma_ou_404(db, id_turma)
    # Qualquer matrícula (de qualquer situação) bloqueia a exclusão.
    total = db.scalar(
        select(func.count()).select_from(MatriculaTurma).where(MatriculaTurma.id_turma == id_turma)
    )
    try:
        validar_exclusao(total)
    except RegraTurmaError as e:
        raise _http(e)
    db.delete(turma)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
