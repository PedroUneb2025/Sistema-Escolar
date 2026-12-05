"""Transições de status, matrícula online só nas abertas e vários encontros por matéria."""
from datetime import time

from app.models.sala import Sala
from app.models.turma import DiaSemana, StatusTurma
from tests.helpers import _aluno, _disciplina, _headers, _professor, _turma, _usuario


def _cenario(db, client):
    _usuario(db, "sec@sga.edu", "SECRETARIA")
    prof = _professor(db, 1)
    disc = _disciplina(db, "MAT1", "Cálculo I", carga_horaria=60)
    salas = [Sala(codigo=f"S{i}", bloco_predio="A", capacidade=40) for i in (1, 2)]
    db.add_all(salas)
    db.commit()
    return _headers(client, "sec@sga.edu"), prof, disc, salas


def _planejada(client, h, prof, disc, **extra):
    corpo = {"codigo": "MAT1-A", "idDisciplina": disc.id_disciplina, "idProfessor": prof.id_professor,
             "semestre": "2026.2", "vagas": 30, "status": "planejada", "encontros": []}
    corpo.update(extra)
    return client.post("/turmas", json=corpo, headers=h)


def _status(client, h, id_turma, novo):
    return client.patch(f"/turmas/{id_turma}/status", json={"status": novo}, headers=h)


# --------------------------- transições (10) ---------------------------

def test_ciclo_completo_de_status(client, db_session):
    h, prof, disc, salas = _cenario(db_session, client)
    t = _planejada(client, h, prof, disc)
    assert t.status_code == 201 and t.json()["status"] == "planejada"
    id_turma = t.json()["id"]
    client.post(f"/turmas/{id_turma}/encontros", headers=h, json={"encontros": [
        {"idSala": salas[0].id_sala, "diaSemana": "Segunda-feira", "horarioInicio": "08:00", "horarioFim": "10:00"}]})

    aberta = _status(client, h, id_turma, "aberta")
    andamento = _status(client, h, id_turma, "em andamento")

    assert aberta.status_code == 200 and aberta.json()["status"] == "aberta"
    assert andamento.status_code == 200 and andamento.json()["status"] == "em andamento"


def test_so_abre_com_professor_horario_e_sala(client, db_session):
    h, prof, disc, salas = _cenario(db_session, client)
    id_turma = _planejada(client, h, prof, disc).json()["id"]

    sem_horario = _status(client, h, id_turma, "aberta")
    assert sem_horario.status_code == 409
    assert "horário" in sem_horario.json()["detail"] and "sala" in sem_horario.json()["detail"]

    # Também não nasce aberta sem horário e sala.
    nasce_aberta = _planejada(client, h, prof, disc, codigo="MAT1-B", status="aberta")
    assert nasce_aberta.status_code == 409


def test_transicoes_invalidas_retornam_409(client, db_session):
    h, prof, disc, salas = _cenario(db_session, client)
    id_turma = _planejada(client, h, prof, disc).json()["id"]

    pulando = _status(client, h, id_turma, "em andamento")  # planejada -> em andamento
    repetida = _status(client, h, id_turma, "planejada")
    lixo = _status(client, h, id_turma, "xyz")

    assert pulando.status_code == 409 and "Transição inválida" in pulando.json()["detail"]
    assert repetida.status_code == 409
    assert lixo.status_code == 422


def test_cancelada_vale_de_qualquer_status_e_e_final(client, db_session):
    h, prof, disc, salas = _cenario(db_session, client)
    for status_inicial in (StatusTurma.planejada, StatusTurma.aberta, StatusTurma.em_andamento,
                           StatusTurma.encerrada):
        turma = _turma(db_session, prof, f"T-{status_inicial.name}", status=status_inicial)
        assert _status(client, h, turma.id_turma, "cancelada").status_code == 200
        assert _status(client, h, turma.id_turma, "aberta").status_code == 409


def test_encerrar_nao_passa_pelo_status(client, db_session):
    h, prof, disc, salas = _cenario(db_session, client)
    turma = _turma(db_session, prof, "T1", status=StatusTurma.em_andamento)

    resp = _status(client, h, turma.id_turma, "encerrada")

    assert resp.status_code == 409 and "/encerrar" in resp.json()["detail"]


def test_put_tambem_respeita_as_transicoes(client, db_session):
    h, prof, disc, salas = _cenario(db_session, client)
    turma = _turma(db_session, prof, "T1", status=StatusTurma.aberta)
    corpo = {"codigo": "T1", "idDisciplina": turma.id_disciplina, "idProfessor": prof.id_professor,
             "semestre": "2026.2", "vagas": 30, "status": "planejada"}

    resp = client.put(f"/turmas/{turma.id_turma}", json=corpo, headers=h)

    assert resp.status_code == 409


def test_status_legado_fechada_vira_em_andamento(client, db_session):
    h, prof, disc, salas = _cenario(db_session, client)
    resp = client.post("/turmas", headers=h, json={
        "codigo": "OLD", "idDisciplina": disc.id_disciplina, "idProfessor": prof.id_professor,
        "idSala": salas[0].id_sala, "semestre": "2026.2", "diaSemana": "Segunda-feira",
        "horarioInicio": "08:00", "horarioFim": "10:00", "vagas": 30, "status": "fechada"})

    assert resp.status_code == 201 and resp.json()["status"] == "em andamento"
    assert len(client.get("/turmas?status=fechada", headers=h).json()) == 1


def test_so_quem_administra_muda_status(client, db_session):
    h, prof, disc, salas = _cenario(db_session, client)
    turma = _turma(db_session, prof, "T1", status=StatusTurma.planejada)

    resp = _status(client, _headers(client, "prof1@sga.edu"), turma.id_turma, "aberta")

    assert resp.status_code == 403
    assert _status(client, h, 999, "aberta").status_code == 404


# ----------------- matrícula online só lista as abertas -----------------

def test_aluno_so_enxerga_turmas_abertas(client, db_session):
    h, prof, disc, salas = _cenario(db_session, client)
    _aluno(db_session, 1)
    for status in (StatusTurma.planejada, StatusTurma.aberta, StatusTurma.em_andamento,
                   StatusTurma.encerrada, StatusTurma.cancelada):
        _turma(db_session, prof, f"T-{status.name}", status=status)
    aluno = _headers(client, "aluno1@sga.edu")

    do_aluno = client.get("/turmas", headers=aluno).json()
    do_aluno_forcando = client.get("/turmas?status=cancelada", headers=aluno).json()
    da_secretaria = client.get("/turmas", headers=h).json()
    para_matricula = client.get("/turmas?paraMatricula=true", headers=h).json()

    assert [t["codigo"] for t in do_aluno] == ["T-aberta"]
    assert [t["codigo"] for t in do_aluno_forcando] == ["T-aberta"]  # o filtro não burla a regra
    assert len(da_secretaria) == 5
    assert [t["codigo"] for t in para_matricula] == ["T-aberta"]


def test_matricula_so_em_turma_aberta(client, db_session):
    h, prof, disc, salas = _cenario(db_session, client)
    _aluno(db_session, 1)
    planejada = _turma(db_session, prof, "T-P", status=StatusTurma.planejada)
    aluno = _headers(client, "aluno1@sga.edu")

    resp = client.post("/matriculas", json={"id_turma": planejada.id_turma}, headers=aluno)

    assert resp.status_code == 409 and "planejada" in resp.json()["detail"]


# ------------------------- vários encontros (12) -------------------------

def _enc(sala, dia, ini, fim):
    return {"idSala": sala.id_sala, "diaSemana": dia, "horarioInicio": ini, "horarioFim": fim}


def test_adiciona_e_remove_encontros(client, db_session):
    h, prof, disc, salas = _cenario(db_session, client)
    id_turma = _planejada(client, h, prof, disc).json()["id"]

    um = client.post(f"/turmas/{id_turma}/encontros", headers=h,
                     json={"encontros": [_enc(salas[0], "Segunda-feira", "08:00", "10:00")]})
    dois = client.post(f"/turmas/{id_turma}/encontros", headers=h, json={"encontros": [
        _enc(salas[1], "Quarta-feira", "10:00", "12:00"), _enc(salas[1], "Sexta-feira", "10:00", "12:00")]})

    assert um.status_code == 201 and len(um.json()["encontros"]) == 1
    assert dois.status_code == 201 and len(dois.json()["encontros"]) == 3
    primeiro_id = dois.json()["encontros"][0]["id"]
    removido = client.delete(f"/turmas/{id_turma}/encontros/{primeiro_id}", headers=h)
    assert removido.status_code == 200 and len(removido.json()["encontros"]) == 2
    assert client.delete(f"/turmas/{id_turma}/encontros/{primeiro_id}", headers=h).status_code == 404


def test_encontro_novo_que_conflita_nao_e_salvo(client, db_session):
    h, prof, disc, salas = _cenario(db_session, client)
    existente = _turma(db_session, _professor(db_session, 2), "OUTRA", dia=DiaSemana.QUA,
                       ini=time(10), fim=time(12))
    sala_da_outra = db_session.query(Sala).filter_by(codigo="S-OUTRA").one()
    id_turma = _planejada(client, h, prof, disc).json()["id"]

    resp = client.post(f"/turmas/{id_turma}/encontros", headers=h, json={"encontros": [
        _enc(salas[0], "Segunda-feira", "08:00", "10:00"),            # livre
        _enc(sala_da_outra, "Quarta-feira", "11:00", "13:00")]})      # sala ocupada pela OUTRA

    assert resp.status_code == 409 and "sala S-OUTRA" in resp.json()["detail"]
    assert client.get(f"/turmas/{id_turma}", headers=h).json()["encontros"] == []  # nada foi gravado
    assert existente.id_turma  # (a outra turma segue intacta)


def test_nao_remove_o_unico_encontro_de_materia_aberta(client, db_session):
    h, prof, disc, salas = _cenario(db_session, client)
    turma = _turma(db_session, prof, "T1", status=StatusTurma.aberta)
    id_encontro = client.get(f"/turmas/{turma.id_turma}", headers=h).json()["encontros"][0]["id"]

    resp = client.delete(f"/turmas/{turma.id_turma}/encontros/{id_encontro}", headers=h)

    assert resp.status_code == 409


def test_put_com_formato_antigo_edita_so_o_primeiro_encontro(client, db_session):
    h, prof, disc, salas = _cenario(db_session, client)
    turma = _turma(db_session, prof, "T1")
    client.post(f"/turmas/{turma.id_turma}/encontros", headers=h,
                json={"encontros": [_enc(salas[1], "Sexta-feira", "14:00", "16:00")]})
    sala_t1 = db_session.query(Sala).filter_by(codigo="S-T1").one()

    resp = client.put(f"/turmas/{turma.id_turma}", headers=h, json={
        "codigo": "T1", "idDisciplina": turma.id_disciplina, "idProfessor": prof.id_professor,
        "idSala": sala_t1.id_sala, "semestre": "2026.2", "diaSemana": "Terça-feira",
        "horarioInicio": "08:00", "horarioFim": "10:00", "vagas": 30, "status": "aberta"})

    assert resp.status_code == 200
    dias = [e["diaSemana"] for e in resp.json()["encontros"]]
    assert dias == ["Terça-feira", "Sexta-feira"]  # o 2º encontro foi preservado


def test_put_sem_horario_nao_mexe_nos_encontros(client, db_session):
    h, prof, disc, salas = _cenario(db_session, client)
    turma = _turma(db_session, prof, "T1")

    resp = client.put(f"/turmas/{turma.id_turma}", headers=h, json={
        "codigo": "T1", "idDisciplina": turma.id_disciplina, "idProfessor": prof.id_professor,
        "semestre": "2026.2", "vagas": 20, "status": "aberta"})

    assert resp.status_code == 200
    assert resp.json()["vagas"] == 20 and len(resp.json()["encontros"]) == 1


def test_formato_antigo_incompleto_retorna_422(client, db_session):
    h, prof, disc, salas = _cenario(db_session, client)

    resp = client.post("/turmas", headers=h, json={
        "codigo": "X", "idDisciplina": disc.id_disciplina, "idProfessor": prof.id_professor,
        "semestre": "2026.2", "vagas": 30, "diaSemana": "Segunda-feira"})

    assert resp.status_code == 422


def test_matricula_confere_todos_os_encontros_do_aluno(client, db_session):
    h, prof, disc, salas = _cenario(db_session, client)
    _aluno(db_session, 1)
    aluno = _headers(client, "aluno1@sga.edu")
    t1 = _turma(db_session, prof, "T1", dia=DiaSemana.SEG, ini=time(8), fim=time(10))
    t2 = _turma(db_session, _professor(db_session, 2), "T2", dia=DiaSemana.TER, ini=time(8), fim=time(10))
    # T2 ganha um 2º encontro na segunda, que pisa em T1.
    client.post(f"/turmas/{t2.id_turma}/encontros", headers=h,
                json={"encontros": [_enc(salas[0], "Segunda-feira", "09:00", "11:00")]})
    assert client.post("/matriculas", json={"id_turma": t1.id_turma}, headers=aluno).status_code == 201

    resp = client.post("/matriculas", json={"id_turma": t2.id_turma}, headers=aluno)

    assert resp.status_code == 409 and "Conflito de horário" in resp.json()["detail"]


def test_painel_do_aluno_mostra_todos_os_encontros(client, db_session):
    h, prof, disc, salas = _cenario(db_session, client)
    _aluno(db_session, 1)
    aluno = _headers(client, "aluno1@sga.edu")
    turma = _turma(db_session, prof, "T1", dia=DiaSemana.SEG, ini=time(8), fim=time(10))
    client.post(f"/turmas/{turma.id_turma}/encontros", headers=h,
                json={"encontros": [_enc(salas[1], "Quinta-feira", "14:00", "16:00")]})
    client.post("/matriculas", json={"id_turma": turma.id_turma}, headers=aluno)

    painel = client.get("/academico/minhas-turmas", headers=aluno).json()
    minhas = client.get("/matriculas/minhas", headers=aluno).json()

    assert len(painel) == 1
    horarios = painel[0]["horarios"]
    assert [(x["diaSemana"], x["diaSemanaNumero"], x["horarioInicio"], x["sala"]) for x in horarios] == [
        ("Segunda-feira", 1, "08:00", "S-T1"), ("Quinta-feira", 4, "14:00", "S2")]
    assert painel[0]["sala"] == "S-T1, S2"
    assert [e["dia_semana"] for e in minhas[0]["encontros"]] == ["SEG", "QUI"]
    assert minhas[0]["dia_semana"] == "SEG"  # contrato antigo = 1º encontro


def test_excluir_sala_em_uso_por_encontro_retorna_409(client, db_session):
    h, prof, disc, salas = _cenario(db_session, client)
    id_turma = _planejada(client, h, prof, disc).json()["id"]
    client.post(f"/turmas/{id_turma}/encontros", headers=h,
                json={"encontros": [_enc(salas[1], "Sexta-feira", "14:00", "16:00")]})

    assert client.delete(f"/salas/{salas[1].id_sala}", headers=h).status_code == 409
    assert client.delete(f"/salas/{salas[0].id_sala}", headers=h).status_code == 204
