from datetime import date

from app.models.turma import FrequenciaAula, MatriculaTurma
from tests.helpers import _aluno, _headers, _professor, _turma, _usuario


def _matricula(db, n_aluno, turma):
    m = MatriculaTurma(id_aluno=_aluno(db, n_aluno).id_aluno, id_turma=turma.id_turma)
    db.add(m)
    db.commit()
    db.refresh(m)
    return m


def _falta(db, m, dia, qtd, justificativa=None):
    db.add(FrequenciaAula(id_matricula_turma=m.id_matricula_turma, data_aula=dia,
                          quantidade_faltas=qtd, justificativa=justificativa))
    db.commit()


def test_aluno_ve_as_faltas_por_data(client, db_session):
    turma = _turma(db_session, _professor(db_session, 1), "T1")
    m = _matricula(db_session, 1, turma)
    _falta(db_session, m, date(2026, 3, 9), 1)
    _falta(db_session, m, date(2026, 3, 2), 2, "Atestado")
    _falta(db_session, m, date(2026, 3, 16), 0)  # presença: não aparece

    resp = client.get(f"/academico/minhas-turmas/{m.id_matricula_turma}/faltas",
                      headers=_headers(client, "aluno1@sga.edu"))

    assert resp.status_code == 200
    corpo = resp.json()
    assert corpo["codigoTurma"] == "T1"
    assert corpo["totalFaltas"] == 3
    assert [f["data"] for f in corpo["faltas"]] == ["2026-03-02", "2026-03-09"]
    assert corpo["faltas"][0] == {"data": "2026-03-02", "faltas": 2, "justificativa": "Atestado"}


def test_sem_faltas_devolve_lista_vazia(client, db_session):
    m = _matricula(db_session, 1, _turma(db_session, _professor(db_session, 1), "T1"))

    resp = client.get(f"/academico/minhas-turmas/{m.id_matricula_turma}/faltas",
                      headers=_headers(client, "aluno1@sga.edu"))

    assert resp.status_code == 200
    assert resp.json()["faltas"] == [] and resp.json()["totalFaltas"] == 0


def test_aluno_nao_ve_faltas_de_outro_aluno(client, db_session):
    turma = _turma(db_session, _professor(db_session, 1), "T1")
    m1 = _matricula(db_session, 1, turma)
    _aluno(db_session, 2)

    resp = client.get(f"/academico/minhas-turmas/{m1.id_matricula_turma}/faltas",
                      headers=_headers(client, "aluno2@sga.edu"))

    assert resp.status_code == 404
    assert client.get("/academico/minhas-turmas/9999/faltas",
                      headers=_headers(client, "aluno2@sga.edu")).status_code == 404


def test_so_aluno_acessa_as_faltas(client, db_session):
    m = _matricula(db_session, 1, _turma(db_session, _professor(db_session, 1), "T1"))
    _usuario(db_session, "sec@sga.edu", "SECRETARIA")
    url = f"/academico/minhas-turmas/{m.id_matricula_turma}/faltas"

    assert client.get(url, headers=_headers(client, "sec@sga.edu")).status_code == 403
    assert client.get(url, headers=_headers(client, "prof1@sga.edu")).status_code == 403
    assert client.get(url).status_code == 401
