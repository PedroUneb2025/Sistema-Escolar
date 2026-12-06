"""Regras de notas, frequência, situação e resumo da turma, sem banco.

Regra de aprovação (task "Registrar notas e média final"):
- aprovado: média >= 7,0 E frequência >= 75%;
- reprovado por falta: frequência < 75% (mesmo se a nota também falhar);
- reprovado por nota: frequência ok, média < 7,0.
"""
from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable, Optional

from app.services.turma_regras import RegraTurmaError

MEDIA_MINIMA_APROVACAO = 7.0
FREQUENCIA_MINIMA_APROVACAO = 75.0
SITUACAO_TRANCADA = "trancado"
STATUS_TURMA_SEM_EDICAO = ("encerrada", "cancelada")
PERFIS_LANCAM_NOTA = ("SECRETARIA", "ADMIN")


def arredondar(valor: float, casas: int = 2) -> float:
    """Arredonda meio para cima (7,125 -> 7,13), como o professor faria na mão."""
    quantum = Decimal(1).scaleb(-casas)
    return float(Decimal(str(valor)).quantize(quantum, rounding=ROUND_HALF_UP))


def validar_notas(nota_1: Optional[float], nota_2: Optional[float],
                  nota_3: Optional[float] = None) -> None:
    for nome, nota in (("nota_1", nota_1), ("nota_2", nota_2), ("nota_3", nota_3)):
        if nota is not None and not (0 <= nota <= 10):
            raise RegraTurmaError(f"A {nome} deve estar entre 0 e 10.", 422)


def calcular_media(nota_1: Optional[float], nota_2: Optional[float],
                   nota_3: Optional[float] = None) -> Optional[float]:
    """Média das notas LANÇADAS (uma só nota já vale como média); None se nenhuma."""
    lancadas = [n for n in (nota_1, nota_2, nota_3) if n is not None]
    if not lancadas:
        return None
    return arredondar(sum(lancadas) / len(lancadas))


def validar_turma_editavel(status_turma: str) -> None:
    """Turma encerrada (ou cancelada) não aceita mais chamada nem notas (409)."""
    if status_turma in STATUS_TURMA_SEM_EDICAO:
        raise RegraTurmaError(
            f"A turma está {status_turma}: chamada e notas não podem mais ser alteradas.", 409)


def validar_nota_frequencia(nota_final: Optional[float],
                            frequencia: Optional[float]) -> None:
    if nota_final is not None and not (0 <= nota_final <= 10):
        raise RegraTurmaError("A nota final deve estar entre 0 e 10.", 422)
    if frequencia is not None and not (0 <= frequencia <= 100):
        raise RegraTurmaError("A frequência deve estar entre 0 e 100.", 422)


def validar_matricula_editavel(id_turma_da_matricula: int, id_turma: int,
                               situacao: str) -> None:
    if id_turma_da_matricula != id_turma:
        raise RegraTurmaError("Matrícula não encontrada nesta turma.", 404)
    if situacao == SITUACAO_TRANCADA:
        raise RegraTurmaError(
            "Não é possível alterar nota ou frequência de matrícula trancada.", 409)


def pode_lancar_nota(perfis: Iterable[str], eh_professor_da_turma: bool) -> bool:
    """Professor dono da turma, SECRETARIA e ADMIN. Os demais: 403."""
    p = {x.upper() for x in perfis}
    return eh_professor_da_turma or bool(p & set(PERFIS_LANCAM_NOTA))


def exigir_permissao_turma(perfis: Iterable[str], eh_professor_da_turma: bool, acao: str) -> None:
    """403 para quem não é o professor da turma, SECRETARIA ou ADMIN (professor de outra turma)."""
    if not pode_lancar_nota(perfis, eh_professor_da_turma):
        raise RegraTurmaError(f"Você não tem permissão para {acao} nesta turma.", 403)


def exigir_permissao_nota(perfis: Iterable[str], eh_professor_da_turma: bool) -> None:
    exigir_permissao_turma(perfis, eh_professor_da_turma, "lançar notas")


def situacao_sugerida(nota_final: Optional[float],
                      frequencia: Optional[float]) -> Optional[str]:
    """'aprovado', 'reprovado_falta' ou 'reprovado_nota'; None se faltar dado.

    Se nota e frequência falham ao mesmo tempo, vale a falta. Só calcula; quem
    grava a situação é o encerramento da turma (POST /turmas/{id}/encerrar).
    """
    if nota_final is None or frequencia is None:
        return None
    if frequencia < FREQUENCIA_MINIMA_APROVACAO:
        return "reprovado_falta"
    if nota_final < MEDIA_MINIMA_APROVACAO:
        return "reprovado_nota"
    return "aprovado"


def matriculas_pendentes(matriculas: Iterable[dict]) -> list[dict]:
    """Matrículas em curso (situação 'matriculado') a que falta nota final ou frequência.

    Cada item: {'id', 'nota_final', 'frequencia', 'situacao'}. Quem já tem outra
    situação (aprovado, trancado...) não entra no encerramento.
    """
    return [m for m in matriculas
            if m.get("situacao") == "matriculado"
            and (m.get("nota_final") is None or m.get("frequencia") is None)]


def resumo_turma(matriculas: Iterable[dict]) -> dict:
    """Cada item: {'nota_final': float|None, 'frequencia': float|None, 'situacao': str}."""
    itens = list(matriculas)
    notas = [m["nota_final"] for m in itens if m.get("nota_final") is not None]
    freqs = [m["frequencia"] for m in itens if m.get("frequencia") is not None]
    contagem: dict = {}
    previsao = {"aprovado": 0, "reprovado_nota": 0, "reprovado_falta": 0, "indefinida": 0}
    for m in itens:
        contagem[m["situacao"]] = contagem.get(m["situacao"], 0) + 1
        if m["situacao"] == "matriculado":
            prevista = situacao_sugerida(m.get("nota_final"), m.get("frequencia"))
            previsao[prevista or "indefinida"] += 1
    return {
        "totalAlunos": len(itens),
        "mediaNotas": round(sum(notas) / len(notas), 2) if notas else None,
        "frequenciaMedia": round(sum(freqs) / len(freqs), 2) if freqs else None,
        "contagemPorSituacao": contagem,
        # Só quem ainda está cursando; "indefinida" = falta nota ou frequência.
        "situacaoPrevista": previsao,
    }
