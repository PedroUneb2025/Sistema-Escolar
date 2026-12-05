"""Notas 1 e 2 com média, chamada por data com recálculo de frequência e encerramento da turma."""
from datetime import timedelta

from sqlalchemy import select

from app.models.auditoria import LogAuditoria
from app.models.turma import FrequenciaAula, MatriculaTurma, SituacaoMatricula, StatusTurma
from app.services.chamada_regras import hoje_brasilia
from tests.helpers import _aluno, _disciplina, _headers, _professor, _turma, _usuario


def _matricular(db, aluno, turma, **campos):
    m = MatriculaTurma(id_aluno=aluno.id_aluno, id_turma=turma.id_turma, **campos)
    db.add(m)
    db.commit()
    db.refresh(m)
    return m


def _url_nota(turma, m):
    return f"/turmas/{turma.id_turma}/matriculas/{m.id_matricula_turma}"


def _url_chamada(turma, dia):
    return f"/turmas/{turma.id_turma}/chamadas/{dia.isoformat()}"


def _turma_com_carga(db, prof, codigo="T1", carga=60, status=StatusTurma.em_andamento):
    disc = _disciplina(db, f"D-{codigo}", f"Disciplina {codigo}", carga_horaria=carga)
    return _turma(db, prof, codigo, disciplina=disc, status=status)


# ------------------------- notas e média final (18) -------------------------

def test_media_das_notas_lancadas_vira_nota_final(client, db_session):
    turma = _turma_com_carga(db_session, _professor(db_session, 1))
    m = _matricular(db_session, _aluno(db_session, 1), turma)
    h = _headers(client, "prof1@sga.edu")

    primeira = client.patch(_url_nota(turma, m), json={"nota_1": 8}, headers=h)
    segunda = client.patch(_url_nota(turma, m), json={"nota_2": 6}, headers=h)

    assert primeira.json()["nota_final"] == 8.0  # uma nota só já é a média
    assert segunda.json()["nota_1"] == 8.0 and segunda.json()["nota_2"] == 6.0
    assert segunda.json()["nota_final"] == 7.0


def test_notas_fora_de_0_a_10_retornam_422(client, db_session):
    turma = _turma_com_carga(db_session, _professor(db_session, 1))
    m = _matricular(db_session, _aluno(db_session, 1), turma)
    h = _headers(client, "prof1@sga.edu")

    assert client.patch(_url_nota(turma, m), json={"nota_1": 10.5}, headers=h).status_code == 422
    assert client.patch(_url_nota(turma, m), json={"nota_2": -1}, headers=h).status_code == 422
    assert client.patch(_url_nota(turma, m), json={"nota_1": 0}, headers=h).status_code == 200
    assert client.patch(_url_nota(turma, m), json={"nota_2": 10}, headers=h).status_code == 200


def test_nao_aceita_nota_final_junto_com_notas(client, db_session):
    turma = _turma_com_carga(db_session, _professor(db_session, 1))
    m = _matricular(db_session, _aluno(db_session, 1), turma)

    resp = client.patch(_url_nota(turma, m), json={"nota_1": 8, "nota_final": 9},
                        headers=_headers(client, "prof1@sga.edu"))

    assert resp.status_code == 422


def test_situacao_prevista_segue_a_regra_de_aprovacao(client, db_session):
    turma = _turma_com_carga(db_session, _professor(db_session, 1))
    h = _headers(client, "prof1@sga.edu")
    casos = [(7.0, 75, "aprovado"), (6.9, 90, "reprovado_nota"), (9, 74.9, "reprovado_falta"),
             (3, 50, "reprovado_falta")]  # os dois falham: vale a falta
    for n, (nota, freq, esperado) in enumerate(casos, start=1):
        m = _matricular(db_session, _aluno(db_session, n), turma)
        resp = client.patch(_url_nota(turma, m), json={"nota_1": nota, "nota_2": nota, "frequencia": freq}, headers=h)
        assert resp.json()["situacao_prevista"] == esperado
        assert resp.json()["situacao"] == "matriculado"  # só o encerramento grava a situação


def test_resumo_traz_a_situacao_prevista(client, db_session):
    turma = _turma_com_carga(db_session, _professor(db_session, 1))
    _matricular(db_session, _aluno(db_session, 1), turma, nota_final=8, frequencia=90)
    _matricular(db_session, _aluno(db_session, 2), turma, nota_final=5, frequencia=90)
    _matricular(db_session, _aluno(db_session, 3), turma)

    resp = client.get(f"/turmas/{turma.id_turma}/resumo", headers=_headers(client, "prof1@sga.edu"))

    assert resp.json()["situacaoPrevista"] == {
        "aprovado": 1, "reprovado_nota": 1, "reprovado_falta": 0, "indefinida": 1}


def test_painel_do_aluno_mostra_notas_e_situacao_prevista(client, db_session):
    turma = _turma_com_carga(db_session, _professor(db_session, 1))
    aluno = _aluno(db_session, 1)
    _matricular(db_session, aluno, turma, nota_1=8, nota_2=6, nota_final=7, frequencia=80)

    painel = client.get("/academico/minhas-turmas", headers=_headers(client, "aluno1@sga.edu")).json()

    assert (painel[0]["nota1"], painel[0]["nota2"], painel[0]["notaFinal"]) == (8.0, 6.0, 7.0)
    assert painel[0]["situacaoPrevista"] == "aprovado"


def test_turma_encerrada_nao_aceita_nota(client, db_session):
    turma = _turma_com_carga(db_session, _professor(db_session, 1), status=StatusTurma.encerrada)
    m = _matricular(db_session, _aluno(db_session, 1), turma)

    resp = client.patch(_url_nota(turma, m), json={"nota_1": 8}, headers=_headers(client, "prof1@sga.edu"))

    assert resp.status_code == 409 and "encerrada" in resp.json()["detail"]


# ------------------------------ chamada (20) ------------------------------

def test_get_chamada_lista_alunos_com_zero_faltas(client, db_session):
    turma = _turma_com_carga(db_session, _professor(db_session, 1))
    _matricular(db_session, _aluno(db_session, 2), turma)
    _matricular(db_session, _aluno(db_session, 1), turma)
    _matricular(db_session, _aluno(db_session, 3), turma, situacao=SituacaoMatricula.trancado)

    resp = client.get(_url_chamada(turma, hoje_brasilia()), headers=_headers(client, "prof1@sga.edu"))

    assert resp.status_code == 200
    corpo = resp.json()
    assert [r["nome"] for r in corpo["registros"]] == ["Aluno 1", "Aluno 2"]  # sem o trancado
    assert all(r["faltas"] == 0 for r in corpo["registros"])
    assert corpo["cargaHoraria"] == 60 and corpo["aviso"] is None


def test_registra_chamada_e_recalcula_a_frequencia(client, db_session):
    turma = _turma_com_carga(db_session, _professor(db_session, 1), carga=60)
    m1 = _matricular(db_session, _aluno(db_session, 1), turma)
    m2 = _matricular(db_session, _aluno(db_session, 2), turma)
    h = _headers(client, "prof1@sga.edu")
    dia1, dia2 = hoje_brasilia() - timedelta(days=2), hoje_brasilia() - timedelta(days=1)

    r1 = client.put(_url_chamada(turma, dia1), headers=h, json={
        "conteudoMinistrado": "Limites",
        "registros": [{"idMatriculaTurma": m1.id_matricula_turma, "faltas": 3, "justificativa": "Atestado"},
                      {"idMatriculaTurma": m2.id_matricula_turma, "faltas": 0}]})
    r2 = client.put(_url_chamada(turma, dia2), headers=h, json={
        "registros": [{"idMatriculaTurma": m1.id_matricula_turma, "faltas": 12}]})

    assert r1.status_code == 200 and r2.status_code == 200
    por_aluno = {r["nome"]: r for r in r1.json()["registros"]}
    assert por_aluno["Aluno 1"]["faltas"] == 3 and por_aluno["Aluno 1"]["justificativa"] == "Atestado"
    assert por_aluno["Aluno 1"]["frequencia"] == 95.0  # 100 x (1 - 3/60)
    assert por_aluno["Aluno 2"]["frequencia"] == 100.0
    assert r1.json()["conteudoMinistrado"] == "Limites"
    db_session.expire_all()
    # 3 + 12 faltas em 60 h de carga: 100 x (1 - 15/60) = 75
    assert float(db_session.get(MatriculaTurma, m1.id_matricula_turma).frequencia) == 75.0


def test_chamada_repetida_na_mesma_data_edita_e_nao_duplica(client, db_session):
    turma = _turma_com_carga(db_session, _professor(db_session, 1), carga=40)
    m = _matricular(db_session, _aluno(db_session, 1), turma)
    h = _headers(client, "prof1@sga.edu")
    dia = hoje_brasilia() - timedelta(days=1)

    client.put(_url_chamada(turma, dia), headers=h,
               json={"registros": [{"idMatriculaTurma": m.id_matricula_turma, "faltas": 4}]})
    resp = client.put(_url_chamada(turma, dia), headers=h,
                      json={"registros": [{"idMatriculaTurma": m.id_matricula_turma, "faltas": 2}]})

    assert resp.status_code == 200 and resp.json()["registros"][0]["faltas"] == 2
    linhas = db_session.scalars(select(FrequenciaAula)).all()
    assert len(linhas) == 1 and linhas[0].quantidade_faltas == 2
    assert resp.json()["registros"][0]["frequencia"] == 95.0  # 100 x (1 - 2/40): refeito, não somado


def test_chamada_com_data_futura_retorna_422(client, db_session):
    turma = _turma_com_carga(db_session, _professor(db_session, 1))
    m = _matricular(db_session, _aluno(db_session, 1), turma)
    amanha = hoje_brasilia() + timedelta(days=1)

    resp = client.put(_url_chamada(turma, amanha), headers=_headers(client, "prof1@sga.edu"),
                      json={"registros": [{"idMatriculaTurma": m.id_matricula_turma, "faltas": 1}]})

    assert resp.status_code == 422 and "futura" in resp.json()["detail"]
    assert db_session.scalars(select(FrequenciaAula)).all() == []


def test_hoje_pode(client, db_session):
    turma = _turma_com_carga(db_session, _professor(db_session, 1))
    m = _matricular(db_session, _aluno(db_session, 1), turma)

    resp = client.put(_url_chamada(turma, hoje_brasilia()), headers=_headers(client, "prof1@sga.edu"),
                      json={"registros": [{"idMatriculaTurma": m.id_matricula_turma, "faltas": 1}]})

    assert resp.status_code == 200


def test_sem_carga_horaria_salva_as_faltas_e_avisa(client, db_session):
    turma = _turma_com_carga(db_session, _professor(db_session, 1), carga=None)
    m = _matricular(db_session, _aluno(db_session, 1), turma, frequencia=88)
    dia = hoje_brasilia() - timedelta(days=1)

    resp = client.put(_url_chamada(turma, dia), headers=_headers(client, "prof1@sga.edu"),
                      json={"registros": [{"idMatriculaTurma": m.id_matricula_turma, "faltas": 5}]})

    assert resp.status_code == 200
    assert "carga horária" in resp.json()["aviso"]
    assert resp.json()["registros"][0]["faltas"] == 5          # faltas guardadas
    assert resp.json()["registros"][0]["frequencia"] == 88.0   # frequência intocada
    assert "carga horária" in client.get(_url_chamada(turma, dia), headers=_headers(client, "prof1@sga.edu")).json()["aviso"]


def test_professor_de_outra_turma_recebe_403_na_chamada(client, db_session):
    turma = _turma_com_carga(db_session, _professor(db_session, 1))
    _professor(db_session, 2)
    m = _matricular(db_session, _aluno(db_session, 1), turma)
    outro = _headers(client, "prof2@sga.edu")
    dia = hoje_brasilia() - timedelta(days=1)

    put = client.put(_url_chamada(turma, dia), headers=outro,
                     json={"registros": [{"idMatriculaTurma": m.id_matricula_turma, "faltas": 1}]})
    get = client.get(_url_chamada(turma, dia), headers=outro)
    aluno = client.get(_url_chamada(turma, dia), headers=_headers(client, "aluno1@sga.edu"))

    assert put.status_code == 403 and get.status_code == 403 and aluno.status_code == 403
    assert client.get(_url_chamada(turma, dia)).status_code == 401


def test_secretaria_tambem_faz_chamada_e_turma_inexistente_404(client, db_session):
    turma = _turma_com_carga(db_session, _professor(db_session, 1))
    _usuario(db_session, "sec@sga.edu", "SECRETARIA")
    h = _headers(client, "sec@sga.edu")

    assert client.get(_url_chamada(turma, hoje_brasilia()), headers=h).status_code == 200
    assert client.get("/turmas/999/chamadas/2026-01-01", headers=h).status_code == 404


def test_chamada_com_matricula_de_outra_turma_ou_repetida(client, db_session):
    prof = _professor(db_session, 1)
    turma = _turma_com_carga(db_session, prof, "T1")
    outra = _turma_com_carga(db_session, prof, "T2")
    m_outra = _matricular(db_session, _aluno(db_session, 1), outra)
    m = _matricular(db_session, _aluno(db_session, 2), turma)
    h = _headers(client, "prof1@sga.edu")
    dia = hoje_brasilia() - timedelta(days=1)

    estranha = client.put(_url_chamada(turma, dia), headers=h,
                          json={"registros": [{"idMatriculaTurma": m_outra.id_matricula_turma, "faltas": 1}]})
    repetida = client.put(_url_chamada(turma, dia), headers=h, json={"registros": [
        {"idMatriculaTurma": m.id_matricula_turma, "faltas": 1},
        {"idMatriculaTurma": m.id_matricula_turma, "faltas": 2}]})
    negativa = client.put(_url_chamada(turma, dia), headers=h,
                          json={"registros": [{"idMatriculaTurma": m.id_matricula_turma, "faltas": -1}]})

    assert estranha.status_code == 404
    assert repetida.status_code == 422
    assert negativa.status_code == 422


def test_turma_encerrada_nao_aceita_chamada_mas_pode_ser_consultada(client, db_session):
    turma = _turma_com_carga(db_session, _professor(db_session, 1), status=StatusTurma.encerrada)
    m = _matricular(db_session, _aluno(db_session, 1), turma, situacao=SituacaoMatricula.aprovado)
    h = _headers(client, "prof1@sga.edu")
    dia = hoje_brasilia() - timedelta(days=1)

    put = client.put(_url_chamada(turma, dia), headers=h,
                     json={"registros": [{"idMatriculaTurma": m.id_matricula_turma, "faltas": 1}]})
    get = client.get(_url_chamada(turma, dia), headers=h)

    assert put.status_code == 409 and "encerrada" in put.json()["detail"]
    assert get.status_code == 200 and len(get.json()["registros"]) == 1


# --------------------- encerrar a turma e apurar (16) ---------------------

def _url_encerrar(turma):
    return f"/turmas/{turma.id_turma}/encerrar"


def test_encerrar_grava_a_situacao_de_cada_aluno_e_registra_no_log(client, db_session):
    turma = _turma_com_carga(db_session, _professor(db_session, 1))
    ms = {
        "aprovado": _matricular(db_session, _aluno(db_session, 1), turma, nota_final=8, frequencia=90),
        "reprovado_nota": _matricular(db_session, _aluno(db_session, 2), turma, nota_final=5, frequencia=90),
        "reprovado_falta": _matricular(db_session, _aluno(db_session, 3), turma, nota_final=9, frequencia=60),
        "ambos_falham": _matricular(db_session, _aluno(db_session, 4), turma, nota_final=2, frequencia=40),
    }
    trancado = _matricular(db_session, _aluno(db_session, 5), turma, situacao=SituacaoMatricula.trancado)

    resp = client.post(_url_encerrar(turma), headers=_headers(client, "prof1@sga.edu"))

    assert resp.status_code == 200
    corpo = resp.json()
    assert corpo["status"] == "encerrada" and corpo["encerradaPor"] == "prof1@sga.edu"
    assert corpo["contagem"] == {"aprovado": 1, "reprovado_nota": 1, "reprovado_falta": 2}
    db_session.expire_all()
    situacao = lambda m: db_session.get(MatriculaTurma, m.id_matricula_turma).situacao.value  # noqa: E731
    assert situacao(ms["aprovado"]) == "aprovado"
    assert situacao(ms["reprovado_nota"]) == "reprovado_nota"
    assert situacao(ms["reprovado_falta"]) == "reprovado_falta"
    assert situacao(ms["ambos_falham"]) == "reprovado_falta"
    assert situacao(trancado) == "trancado"  # trancado fica como está
    from app.models.turma import Turma
    assert db_session.get(Turma, turma.id_turma).status == StatusTurma.encerrada

    log = db_session.scalars(select(LogAuditoria)).one()
    assert (log.acao, log.entidade, log.id_entidade) == ("turma.encerrar", "turma", turma.id_turma)
    assert log.id_usuario is not None and log.criado_em is not None
    assert log.detalhes["encerrada_por"] == "prof1@sga.edu"


def test_depois_de_encerrar_chamada_e_notas_dao_409(client, db_session):
    turma = _turma_com_carga(db_session, _professor(db_session, 1))
    m = _matricular(db_session, _aluno(db_session, 1), turma, nota_final=8, frequencia=90)
    h = _headers(client, "prof1@sga.edu")
    assert client.post(_url_encerrar(turma), headers=h).status_code == 200
    dia = hoje_brasilia() - timedelta(days=1)

    nota = client.patch(_url_nota(turma, m), json={"nota_1": 10}, headers=h)
    chamada = client.put(_url_chamada(turma, dia), headers=h,
                         json={"registros": [{"idMatriculaTurma": m.id_matricula_turma, "faltas": 1}]})
    de_novo = client.post(_url_encerrar(turma), headers=h)

    assert nota.status_code == 409 and chamada.status_code == 409 and de_novo.status_code == 409


def test_nao_encerra_com_aluno_sem_nota_ou_frequencia(client, db_session):
    turma = _turma_com_carga(db_session, _professor(db_session, 1))
    _matricular(db_session, _aluno(db_session, 1), turma, nota_final=8, frequencia=90)
    _matricular(db_session, _aluno(db_session, 2), turma, nota_final=8)  # falta a frequência

    resp = client.post(_url_encerrar(turma), headers=_headers(client, "prof1@sga.edu"))

    assert resp.status_code == 409 and "Aluno 2" in resp.json()["detail"]
    assert db_session.scalars(select(LogAuditoria)).all() == []  # nada foi gravado
    db_session.expire_all()
    assert {m.situacao.value for m in db_session.scalars(select(MatriculaTurma)).all()} == {"matriculado"}


def test_so_encerra_turma_em_andamento(client, db_session):
    prof = _professor(db_session, 1)
    h = _headers(client, "prof1@sga.edu")
    for n, status in enumerate((StatusTurma.planejada, StatusTurma.aberta, StatusTurma.cancelada), start=1):
        turma = _turma_com_carga(db_session, prof, f"T{n}", status=status)
        resp = client.post(_url_encerrar(turma), headers=h)
        assert resp.status_code == 409 and status.value in resp.json()["detail"]


def test_permissoes_do_encerramento(client, db_session):
    turma = _turma_com_carga(db_session, _professor(db_session, 1))
    _professor(db_session, 2)
    _aluno(db_session, 1)
    _usuario(db_session, "sec@sga.edu", "SECRETARIA")

    assert client.post(_url_encerrar(turma), headers=_headers(client, "prof2@sga.edu")).status_code == 403
    assert client.post(_url_encerrar(turma), headers=_headers(client, "aluno1@sga.edu")).status_code == 403
    assert client.post(_url_encerrar(turma)).status_code == 401
    assert client.post("/turmas/999/encerrar", headers=_headers(client, "sec@sga.edu")).status_code == 404
    assert client.post(_url_encerrar(turma), headers=_headers(client, "sec@sga.edu")).status_code == 200
