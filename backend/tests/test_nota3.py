import pytest

from app.models.turma import MatriculaTurma
from app.services.notas_regras import calcular_media, validar_notas
from app.services.turma_regras import RegraTurmaError
from tests.helpers import _aluno, _headers, _professor, _turma, _usuario


def test_media_inclui_a_terceira_nota():
    assert calcular_media(8, 6, 7) == 7.0
    assert calcular_media(8, None, 6) == 7.0
    assert calcular_media(None, None, 9) == 9.0
    assert calcular_media(8, 6) == 7.0  # chamada antiga continua valendo
    assert calcular_media(None, None, None) is None


def test_nota_3_fora_da_faixa_e_recusada():
    with pytest.raises(RegraTurmaError) as e:
        validar_notas(5, 5, 10.1)
    assert e.value.status_code == 422 and "nota_3" in e.value.detail


def _matricula(db, n=1):
    turma = _turma(db, _professor(db, n), f"T{n}")
    aluno = _aluno(db, n)
    m = MatriculaTurma(id_aluno=aluno.id_aluno, id_turma=turma.id_turma)
    db.add(m)
    db.commit()
    db.refresh(m)
    return turma, m


def test_lancar_tres_notas_calcula_a_media_e_a_situacao(client, db_session):
    _usuario(db_session, "sec@sga.edu", "SECRETARIA")
    turma, m = _matricula(db_session)
    h = _headers(client, "sec@sga.edu")
    url = f"/turmas/{turma.id_turma}/matriculas/{m.id_matricula_turma}"

    resp = client.patch(url, json={"nota_1": 8, "nota_2": 6, "nota_3": 7, "frequencia": 90}, headers=h)

    assert resp.status_code == 200
    assert resp.json()["nota_3"] == 7.0
    assert resp.json()["nota_final"] == 7.0
    assert resp.json()["situacao_prevista"] == "aprovado"

    resp = client.patch(url, json={"nota_3": 3}, headers=h)  # (8 + 6 + 3) / 3
    assert resp.json()["nota_final"] == 5.67
    assert resp.json()["situacao_prevista"] == "reprovado_nota"

    assert client.patch(url, json={"nota_3": 11}, headers=h).status_code == 422
    assert client.patch(url, json={"nota_3": 5, "nota_final": 9}, headers=h).status_code == 422


def test_painel_do_aluno_mostra_nota_3(client, db_session):
    turma, m = _matricula(db_session)
    m.nota_1, m.nota_2, m.nota_3, m.nota_final = 8, 6, 7, 7
    db_session.commit()

    resp = client.get("/academico/minhas-turmas", headers=_headers(client, "aluno1@sga.edu"))

    assert resp.status_code == 200
    assert resp.json()[0]["nota3"] == 7.0
