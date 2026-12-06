"""
Verifica, contra o MySQL de verdade, que o contador de numeracao (tabela `sequencia`)
nunca entrega o mesmo numero a duas transacoes ao mesmo tempo.

Os testes automaticos (pytest) usam SQLite e nao reproduzem isso: a trava de linha
(SELECT ... FOR UPDATE) e o isolamento de transacoes sao do MySQL.

Nao precisa da API no ar, so do banco (docker compose up -d db). Como usar, na pasta backend:

    python scripts/verificar_corrida_matricula.py

Usa um contador proprio (tipo 'teste_corrida', ano 2099), que e apagado no fim: nao mexe
nas matriculas de verdade. Comeca sem a linha do contador, entao tambem testa a corrida
de DUAS transacoes criando a linha ao mesmo tempo.
Saida com codigo 0 = passou; 1 = numero repetido, buraco ou erro (deadlock).
"""
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import delete  # noqa: E402

from app.db.session import SessionLocal  # noqa: E402
from app.models.sequencia import Sequencia  # noqa: E402
from app.services.numeracao import proximo_numero  # noqa: E402

TIPO = "teste_corrida"
ANO = 2099
THREADS = 24
POR_THREAD = 10  # 24 x 10 = 240 numeros

largada = threading.Barrier(THREADS)


def trabalhar(_indice: int):
    numeros: list[int] = []
    erros: list[str] = []
    largada.wait()  # todos comecam juntos, inclusive a criacao da linha do contador
    for _ in range(POR_THREAD):
        db = SessionLocal()
        try:
            numeros.append(proximo_numero(db, TIPO, ANO))
            db.commit()  # solta a trava, como o cadastro faz
        except Exception as erro:  # noqa: BLE001
            db.rollback()
            erros.append(repr(erro))
        finally:
            db.close()
    return numeros, erros


def limpar() -> None:
    db = SessionLocal()
    try:
        db.execute(delete(Sequencia).where(Sequencia.tipo == TIPO))
        db.commit()
    finally:
        db.close()


def main() -> int:
    limpar()  # garante que a corrida comeca sem a linha do contador
    try:
        with ThreadPoolExecutor(max_workers=THREADS) as pool:
            resultados = list(pool.map(trabalhar, range(THREADS)))
    finally:
        limpar()

    numeros = sorted(n for nums, _ in resultados for n in nums)
    erros = [e for _, errs in resultados for e in errs]
    esperado = list(range(1, THREADS * POR_THREAD + 1))

    repetidos = len(numeros) - len(set(numeros))
    if erros or numeros != esperado:
        print(f"FALHOU: {repetidos} numeros repetidos, {len(erros)} erros "
              f"(deadlock?), {len(numeros)} numeros entregues de {len(esperado)} esperados.")
        for erro in erros[:5]:
            print("  erro:", erro)
        return 1
    print(f"OK: {len(numeros)} numeros entregues a {THREADS} transacoes simultaneas, "
          f"de 1 a {len(numeros)}, sem repeticao, sem buraco e sem erro.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
