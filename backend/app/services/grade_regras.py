"""Regras da grade semanal de uma oferta de curso, sem banco nem FastAPI.

Uma "aula" é um encontro semanal de uma matéria ofertada (turma). A grade agrupa
as aulas por (semestre do curso, turma/identificador): é o conjunto de matérias
que o MESMO grupo de alunos cursa junto.

- Choque: duas matérias do mesmo grupo no mesmo dia e horário.
  - obrigatória x obrigatória: bloqueia (409) ao salvar;
  - com optativa no meio: só avisa (lista de alertas), porque o aluno escolhe.
- Buraco: intervalo livre entre duas aulas do mesmo grupo no mesmo dia.
- Lotação: sala menor que as vagas, ou turma lotada / quase lotada.
"""
from dataclasses import dataclass
from typing import Iterable, Optional, Sequence

from app.services.turma_regras import DIAS_SEMANA, RegraTurmaError, hora_para_minutos

LIMITE_BURACO_MINUTOS = 60       # intervalo livre a partir de 1 h vira "buraco"
LIMITE_QUASE_LOTADA = 0.9        # 90% das vagas ocupadas

OBRIGATORIA = "obrigatoria"
OPTATIVA = "optativa"


@dataclass(frozen=True)
class AulaGrade:
    """Um encontro de uma matéria ofertada."""
    id_turma: Optional[int]
    codigo: str
    disciplina: str
    natureza: Optional[str]          # None = turma antiga, tratada como obrigatória
    semestre_curso: Optional[int]
    identificador: Optional[str]
    status: str
    dia_semana: str                  # por extenso
    inicio: str                      # "HH:MM"
    fim: str                         # "HH:MM"
    sala: str = ""
    professor: str = ""

    @property
    def obrigatoria(self) -> bool:
        return self.natureza != OPTATIVA

    @property
    def grupo(self) -> tuple:
        return (self.semestre_curso, self.identificador)


@dataclass(frozen=True)
class Choque:
    a: AulaGrade
    b: AulaGrade
    dia_semana: str
    inicio: str      # início da sobreposição
    fim: str         # fim da sobreposição

    @property
    def bloqueia(self) -> bool:
        """Só obrigatória com obrigatória impede a grade."""
        return self.a.obrigatoria and self.b.obrigatoria

    @property
    def mensagem(self) -> str:
        return mensagem_choque(self)


@dataclass(frozen=True)
class Buraco:
    semestre_curso: Optional[int]
    identificador: Optional[str]
    dia_semana: str
    inicio: str
    fim: str
    minutos: int


def _hhmm(minutos: int) -> str:
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


def _rotulo_natureza(aula: AulaGrade) -> str:
    return "optativa" if aula.natureza == OPTATIVA else "obrigatória"


def _rotulo_grupo(aula: AulaGrade) -> str:
    partes = []
    if aula.semestre_curso is not None:
        partes.append(f"{aula.semestre_curso}º semestre")
    if aula.identificador:
        partes.append(f"turma {aula.identificador}")
    return ", ".join(partes) if partes else "mesmo grupo"


def mensagem_choque(c: Choque) -> str:
    quando = f"{c.dia_semana}, {c.inicio} às {c.fim}"
    if c.bloqueia:
        return (f"Choque na grade ({_rotulo_grupo(c.a)}): a matéria {c.a.disciplina} "
                f"({c.a.codigo}) e a matéria {c.b.disciplina} ({c.b.codigo}) são "
                f"obrigatórias e ocorrem no mesmo horário ({quando}).")
    return (f"Atenção, choque na grade ({_rotulo_grupo(c.a)}): {c.a.disciplina} "
            f"({c.a.codigo}, {_rotulo_natureza(c.a)}) e {c.b.disciplina} "
            f"({c.b.codigo}, {_rotulo_natureza(c.b)}) ocorrem no mesmo horário ({quando}).")


def _ativas(aulas: Iterable[AulaGrade]) -> list[AulaGrade]:
    return [a for a in aulas if a.status != "cancelada"]


def achar_choques(aulas: Iterable[AulaGrade]) -> list[Choque]:
    """Todos os pares de matérias DIFERENTES do mesmo grupo que se sobrepõem.

    Dois encontros da mesma turma não contam aqui (isso é validado à parte).
    """
    lista = _ativas(aulas)
    choques: list[Choque] = []
    for i, a in enumerate(lista):
        for b in lista[i + 1:]:
            if a.grupo != b.grupo or a.dia_semana != b.dia_semana:
                continue
            if a.id_turma is not None and a.id_turma == b.id_turma:
                continue
            if a.id_turma is None and b.id_turma is None and a.codigo == b.codigo:
                continue
            ini = max(hora_para_minutos(a.inicio), hora_para_minutos(b.inicio))
            fim = min(hora_para_minutos(a.fim), hora_para_minutos(b.fim))
            if ini < fim:
                choques.append(Choque(a, b, a.dia_semana, _hhmm(ini), _hhmm(fim)))
    return choques


def avaliar_choques_da_turma(novas: Sequence[AulaGrade],
                             existentes: Iterable[AulaGrade]) -> tuple[Optional[str], list[str]]:
    """Choques que envolvem a turma que está sendo salva.

    `novas` = encontros da turma (id_turma None se ainda não existe);
    `existentes` = aulas das OUTRAS turmas da mesma oferta (sem a própria).
    Devolve (erro, alertas): erro é a mensagem do primeiro choque obrigatória x
    obrigatória (vira 409); alertas são os choques com optativa.
    """
    novas = list(novas)
    if not novas:
        return None, []
    marca_codigo = {(n.id_turma, n.codigo) for n in novas}
    erro: Optional[str] = None
    alertas: list[str] = []
    for c in achar_choques([*novas, *existentes]):
        envolve = (c.a.id_turma, c.a.codigo) in marca_codigo or (c.b.id_turma, c.b.codigo) in marca_codigo
        if not envolve:
            continue
        if c.bloqueia:
            erro = erro or c.mensagem
        elif c.mensagem not in alertas:
            alertas.append(c.mensagem)
    return erro, alertas


def validar_grade(novas: Sequence[AulaGrade], existentes: Iterable[AulaGrade]) -> list[str]:
    """409 em choque obrigatória x obrigatória; senão devolve a lista de alertas."""
    erro, alertas = avaliar_choques_da_turma(novas, existentes)
    if erro:
        raise RegraTurmaError(erro, 409)
    return alertas


def achar_buracos(aulas: Iterable[AulaGrade],
                  limite_minutos: int = LIMITE_BURACO_MINUTOS) -> list[Buraco]:
    """Intervalos livres de `limite_minutos` ou mais entre aulas do mesmo grupo e dia."""
    por_grupo_dia: dict[tuple, list[tuple[int, int]]] = {}
    for a in _ativas(aulas):
        chave = (*a.grupo, a.dia_semana)
        por_grupo_dia.setdefault(chave, []).append(
            (hora_para_minutos(a.inicio), hora_para_minutos(a.fim)))
    buracos: list[Buraco] = []
    for (semestre, ident, dia), faixas in por_grupo_dia.items():
        faixas.sort()
        fim_atual = faixas[0][1]
        for ini, fim in faixas[1:]:
            if ini - fim_atual >= limite_minutos:
                buracos.append(Buraco(semestre, ident, dia, _hhmm(fim_atual), _hhmm(ini),
                                      ini - fim_atual))
            fim_atual = max(fim_atual, fim)

    def ordem(b: Buraco):
        return (b.semestre_curso if b.semestre_curso is not None else -1,
                b.identificador or "", DIAS_SEMANA.index(b.dia_semana), b.inicio)

    return sorted(buracos, key=ordem)


def alertas_lotacao(vagas_totais: int, ocupadas: Optional[int] = None,
                    salas: Optional[dict[str, int]] = None) -> list[str]:
    """Avisos de lotação. `salas` = {código da sala: capacidade}.

    - sala menor que as vagas: não cabe todo mundo sentado;
    - ocupadas (quando informado): turma lotada ou a partir de 90% das vagas.
    """
    alertas: list[str] = []
    for sala, capacidade in sorted((salas or {}).items()):
        if capacidade < vagas_totais:
            alertas.append(
                f"Lotação: a sala {sala} comporta {capacidade} pessoas, "
                f"mas a matéria oferece {vagas_totais} vagas.")
    if ocupadas is not None and vagas_totais > 0:
        if ocupadas >= vagas_totais:
            alertas.append(f"Lotação: turma lotada ({ocupadas} de {vagas_totais} vagas ocupadas).")
        elif ocupadas / vagas_totais >= LIMITE_QUASE_LOTADA:
            alertas.append(
                f"Lotação: turma quase lotada ({ocupadas} de {vagas_totais} vagas ocupadas).")
    return alertas
