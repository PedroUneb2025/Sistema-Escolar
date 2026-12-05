"""Numeração automática (S5-04; a S5-05 reaproveita o mesmo contador).

Cada tipo de número tem uma linha na tabela `sequencia` (tipo, ano, ultimo). Para gerar o
próximo, a linha é travada (SELECT ... FOR UPDATE) e incrementada na MESMA transação do
cadastro. Duas pessoas cadastrando ao mesmo tempo esperam uma pela outra e recebem números
diferentes. Se o cadastro falhar e der rollback, o número volta junto: não sobram buracos.

Formatos:
    aluno      -> ano + 5 dígitos     202600001   (contador por ano)
    professor  -> P + 5 dígitos       P00001      (contador único, ano 0)

Passou de 99999, o número simplesmente ganha um dígito a mais (2026100000).
"""
from datetime import date

from sqlalchemy import select
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.models.pessoas import Aluno, Professor
from app.models.sequencia import Sequencia

TIPO_ALUNO = "aluno"
TIPO_PROFESSOR = "professor"

# Quantas matrículas já usadas (digitadas à mão antes desta sprint) podem ser puladas.
_MAX_TENTATIVAS = 10_000


def _garantir_linha(db: Session, tipo: str, ano: int) -> None:
    """Cria a linha do contador se ainda não existir, sem erro se duas pessoas criarem juntas.

    No MySQL usa ON DUPLICATE KEY UPDATE (que já trava a linha de forma exclusiva, sem o
    deadlock que o INSERT IGNORE causaria). No SQLite, usado só nos testes, ignora o conflito.
    """
    tabela = Sequencia.__table__
    valores = {"tipo": tipo, "ano": ano, "ultimo": 0}
    if db.get_bind().dialect.name == "mysql":
        comando = mysql_insert(tabela).values(**valores).on_duplicate_key_update(ultimo=tabela.c.ultimo)
    else:
        comando = sqlite_insert(tabela).values(**valores).on_conflict_do_nothing()
    db.execute(comando)


def proximo_numero(db: Session, tipo: str, ano: int = 0) -> int:
    """Devolve o próximo número do contador (1, 2, 3...). Não faz commit: a trava da linha
    dura até o commit ou o rollback de quem chamou."""
    _garantir_linha(db, tipo, ano)
    linha = db.scalar(
        select(Sequencia)
        .where(Sequencia.tipo == tipo, Sequencia.ano == ano)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    linha.ultimo += 1
    db.flush()
    return linha.ultimo


def gerar_matricula_aluno(db: Session, ano: int | None = None) -> str:
    ano = ano or date.today().year
    for _ in range(_MAX_TENTATIVAS):
        candidata = f"{ano}{proximo_numero(db, TIPO_ALUNO, ano):05d}"
        # Matrículas digitadas à mão antes desta sprint nunca são alteradas nem repetidas.
        if db.scalar(select(Aluno.id_aluno).where(Aluno.matricula == candidata)) is None:
            return candidata
    raise RuntimeError("Não foi possível gerar uma matrícula de aluno livre")


def gerar_matricula_funcional(db: Session) -> str:
    for _ in range(_MAX_TENTATIVAS):
        candidata = f"P{proximo_numero(db, TIPO_PROFESSOR, 0):05d}"
        if db.scalar(select(Professor.id_professor).where(Professor.matricula_funcional == candidata)) is None:
            return candidata
    raise RuntimeError("Não foi possível gerar uma matrícula funcional livre")
