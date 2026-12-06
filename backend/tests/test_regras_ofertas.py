"""Regras puras das tasks de oferta/grade/status/notas/chamada (sem banco).

Rodam com:  pytest tests/test_regras_ofertas.py --noconftest
"""
from datetime import date

import pytest

from app.services import chamada_regras as c
from app.services import grade_regras as g
from app.services import notas_regras as n
from app.services import turma_regras as t


def erro(fn, *args):
    with pytest.raises(t.RegraTurmaError) as e:
        fn(*args)
    return e.value


# ------------------------------ status ------------------------------

def test_status_validos_e_legado():
    assert t.STATUS_TURMA == ("planejada", "aberta", "em andamento", "encerrada", "cancelada")
    assert t.normalizar_status("fechada") == "em andamento"
    assert t.normalizar_status("aberta") == "aberta"
    assert erro(t.normalizar_status, "xyz").status_code == 422


@pytest.mark.parametrize("atual,novo", [
    ("planejada", "aberta"), ("aberta", "em andamento"), ("em andamento", "encerrada"),
    ("planejada", "cancelada"), ("aberta", "cancelada"),
    ("em andamento", "cancelada"), ("encerrada", "cancelada"),
])
def test_transicoes_permitidas(atual, novo):
    t.validar_transicao(atual, novo)


@pytest.mark.parametrize("atual,novo", [
    ("planejada", "em andamento"), ("planejada", "encerrada"), ("aberta", "planejada"),
    ("aberta", "encerrada"), ("em andamento", "aberta"), ("encerrada", "aberta"),
    ("cancelada", "aberta"), ("cancelada", "planejada"),
])
def test_transicoes_proibidas_dao_409(atual, novo):
    e = erro(t.validar_transicao, atual, novo)
    assert e.status_code == 409
    assert "Transição inválida" in e.detail


def test_transicao_para_o_mesmo_status_e_409():
    assert erro(t.validar_transicao, "aberta", "aberta").status_code == 409


def test_cancelada_vale_de_qualquer_status_menos_dela_mesma():
    for s in ("planejada", "aberta", "em andamento", "encerrada"):
        t.validar_transicao(s, "cancelada")
    assert erro(t.validar_transicao, "cancelada", "cancelada").status_code == 409


def test_abertura_exige_professor_horario_e_sala():
    enc = t.Encontro("Segunda-feira", "08:00", "10:00", id_sala=1)
    t.validar_abertura(5, [enc])
    assert "professor" in erro(t.validar_abertura, None, [enc]).detail
    e = erro(t.validar_abertura, 5, [])
    assert e.status_code == 409 and "horário" in e.detail and "sala" in e.detail
    assert "sala" in erro(t.validar_abertura, 5, [t.Encontro("Segunda-feira", "08:00", "10:00")]).detail


def test_natureza():
    t.validar_natureza(None)
    t.validar_natureza("optativa")
    assert erro(t.validar_natureza, "extra").status_code == 422


# ------------------------- conflito por encontro -------------------------

def ag(codigo, dia="Segunda-feira", ini="08:00", fim="10:00", sala=1, prof=1, **kw):
    return t.Agenda(codigo=codigo, semestre="2026.2", dia_semana=dia, inicio=ini, fim=fim,
                    id_sala=sala, id_professor=prof, sala=f"S{sala}", professor=f"Prof {prof}", **kw)


def test_mensagem_traz_a_materia_em_conflito():
    # mesmo professor, salas diferentes
    msg = t.achar_conflito(ag("NOVA", sala=1, prof=1), [ag("MAT-A", sala=9, prof=1, disciplina="Cálculo I")])
    assert msg == ("Conflito de horário: o professor Prof 1 já ministra a matéria Cálculo I "
                   "(turma MAT-A) (Segunda-feira, 08:00 às 10:00).")
    # mesma sala, professores diferentes
    msg = t.achar_conflito(ag("NOVA", sala=1, prof=2), [ag("MAT-A", sala=1, prof=7, disciplina="Cálculo I")])
    assert "sala S1" in msg and "matéria Cálculo I (turma MAT-A)" in msg


def test_mensagem_sem_nome_da_materia_continua_igual():
    msg = t.achar_conflito(ag("NOVA", prof=2), [ag("MAT-A", prof=7)])
    assert msg == ("Conflito de horário: a sala S1 já está ocupada pela turma MAT-A "
                   "(Segunda-feira, 08:00 às 10:00).")


def test_qualquer_encontro_conflita_e_qualquer_curso():
    novos = [ag("N", dia="Segunda-feira", sala=1), ag("N", dia="Quarta-feira", sala=2)]
    existentes = [ag("OUTRO-CURSO", dia="Quarta-feira", sala=2, prof=9, disciplina="Física")]
    e = erro(t.validar_conflito_encontros, novos, existentes)
    assert e.status_code == 409 and "Física" in e.detail and "Quarta-feira" in e.detail


def test_sem_conflito_em_dia_diferente_ou_encostado():
    novos = [ag("N", ini="10:00", fim="12:00")]
    t.validar_conflito_encontros(novos, [ag("X", ini="08:00", fim="10:00")])
    t.validar_conflito_encontros(novos, [ag("Y", dia="Terça-feira", ini="10:00", fim="12:00")])


def test_cancelada_e_a_propria_turma_nao_conflitam():
    novos = [ag("N", id_turma=5)]
    t.validar_conflito_encontros(novos, [ag("N", id_turma=5), ag("C", status="cancelada")])


def test_encontros_da_mesma_turma_nao_podem_se_sobrepor():
    novos = [ag("N", ini="08:00", fim="10:00"), ag("N", ini="09:00", fim="11:00", sala=2)]
    e = erro(t.validar_conflito_encontros, novos, [])
    assert e.status_code == 422 and "se sobrepõem" in e.detail
    t.validar_conflito_encontros([ag("N", ini="08:00", fim="10:00"),
                                  ag("N", ini="10:00", fim="12:00", sala=2)], [])


# ------------------------------- grade -------------------------------

def aula(codigo, disc, natureza="obrigatoria", sem=1, ident="A", dia="Segunda-feira",
         ini="08:00", fim="10:00", id_turma=None, status="aberta"):
    return g.AulaGrade(id_turma, codigo, disc, natureza, sem, ident, status, dia, ini, fim)


def test_obrigatoria_com_obrigatoria_bloqueia():
    e = erro(g.validar_grade, [aula("N", "Álgebra", id_turma=None)],
             [aula("M", "Cálculo", id_turma=1)])
    assert e.status_code == 409
    assert "Álgebra" in e.detail and "Cálculo" in e.detail and "obrigatórias" in e.detail


def test_com_optativa_so_avisa():
    alertas = g.validar_grade([aula("N", "Tópicos", natureza="optativa")],
                              [aula("M", "Cálculo", id_turma=1)])
    assert len(alertas) == 1 and "Tópicos" in alertas[0] and "optativa" in alertas[0]
    alertas = g.validar_grade([aula("N", "Cálculo")],
                              [aula("M", "Tópicos", natureza="optativa", id_turma=1)])
    assert len(alertas) == 1


def test_grupos_diferentes_nao_chocam():
    existentes = [aula("M", "Cálculo", sem=2, id_turma=1), aula("P", "Física", ident="B", id_turma=2)]
    assert g.validar_grade([aula("N", "Álgebra")], existentes) == []


def test_horario_encostado_nao_choca():
    assert g.validar_grade([aula("N", "A", ini="10:00", fim="12:00")],
                           [aula("M", "B", id_turma=1)]) == []


def test_cancelada_nao_choca():
    assert g.validar_grade([aula("N", "A")], [aula("M", "B", id_turma=1, status="cancelada")]) == []


def test_choque_que_nao_envolve_a_turma_salva_e_ignorado():
    # M e P já se chocam entre si (dado antigo); salvar N, que não choca, não pode ser barrado.
    existentes = [aula("M", "B", id_turma=1), aula("P", "C", id_turma=2)]
    assert g.validar_grade([aula("N", "A", ini="14:00", fim="16:00")], existentes) == []


def test_edicao_nao_conflita_com_ela_mesma():
    novas = [aula("M", "B", id_turma=1, ini="08:00", fim="10:00"),
             aula("M", "B", id_turma=1, dia="Quarta-feira")]
    assert g.validar_grade(novas, [aula("Z", "Z", id_turma=9, dia="Sexta-feira")]) == []


def test_achar_choques_para_a_grade_inteira():
    aulas = [aula("A", "Cálculo", id_turma=1), aula("B", "Física", id_turma=2, ini="09:00", fim="11:00"),
             aula("C", "Opt", natureza="optativa", id_turma=3, ini="09:30", fim="10:30")]
    choques = g.achar_choques(aulas)
    assert len(choques) == 3
    primeiro = choques[0]
    assert (primeiro.inicio, primeiro.fim, primeiro.bloqueia) == ("09:00", "10:00", True)
    assert [c.bloqueia for c in choques].count(False) == 2


def test_buracos():
    aulas = [aula("A", "X", ini="08:00", fim="10:00", id_turma=1),
             aula("B", "Y", ini="14:00", fim="16:00", id_turma=2),
             aula("C", "Z", ini="16:30", fim="18:00", id_turma=3),   # 30 min: pequeno demais
             aula("D", "W", dia="Terça-feira", ini="08:00", fim="10:00", id_turma=4)]
    buracos = g.achar_buracos(aulas)
    assert len(buracos) == 1
    b = buracos[0]
    assert (b.dia_semana, b.inicio, b.fim, b.minutos) == ("Segunda-feira", "10:00", "14:00", 240)
    assert g.achar_buracos(aulas, limite_minutos=30)[1].minutos == 30


def test_buraco_ignora_aula_cancelada_e_sobreposicao():
    aulas = [aula("A", "X", ini="08:00", fim="12:00", id_turma=1),
             aula("B", "Y", ini="09:00", fim="10:00", id_turma=2),
             aula("C", "Z", ini="13:00", fim="14:00", id_turma=3, status="cancelada")]
    assert g.achar_buracos(aulas) == []


def test_alertas_de_lotacao():
    assert g.alertas_lotacao(40, salas={"A101": 40}) == []
    a = g.alertas_lotacao(50, salas={"A101": 40, "B2": 60})
    assert len(a) == 1 and "A101" in a[0] and "40" in a[0] and "50" in a[0]
    assert "lotada" in g.alertas_lotacao(30, ocupadas=30)[0]
    assert "quase lotada" in g.alertas_lotacao(30, ocupadas=27)[0]
    assert g.alertas_lotacao(30, ocupadas=26) == []


# ------------------------------- notas -------------------------------

def test_media_das_notas_lancadas():
    assert n.calcular_media(8, 6) == 7.0
    assert n.calcular_media(8, None) == 8.0
    assert n.calcular_media(None, 5.5) == 5.5
    assert n.calcular_media(None, None) is None
    assert n.calcular_media(7.5, 7) == 7.25
    assert n.calcular_media(7, 7.25) == 7.13   # meio para cima, não para o par


def test_validar_notas():
    n.validar_notas(0, 10)
    n.validar_notas(None, None)
    assert erro(n.validar_notas, 10.1, 5).status_code == 422
    assert "nota_2" in erro(n.validar_notas, 5, -0.1).detail


def test_situacao_prevista_regras_do_aceite():
    assert n.situacao_sugerida(7.0, 75.0) == "aprovado"
    assert n.situacao_sugerida(6.99, 100) == "reprovado_nota"
    assert n.situacao_sugerida(10, 74.99) == "reprovado_falta"
    assert n.situacao_sugerida(0, 0) == "reprovado_falta"


def test_turma_encerrada_nao_edita():
    n.validar_turma_editavel("aberta")
    n.validar_turma_editavel("em andamento")
    for status in ("encerrada", "cancelada"):
        e = erro(n.validar_turma_editavel, status)
        assert e.status_code == 409 and status in e.detail


def test_pendencias_do_encerramento():
    itens = [
        {"id": 1, "nota_final": 8, "frequencia": 90, "situacao": "matriculado"},
        {"id": 2, "nota_final": None, "frequencia": 90, "situacao": "matriculado"},
        {"id": 3, "nota_final": 8, "frequencia": None, "situacao": "matriculado"},
        {"id": 4, "nota_final": None, "frequencia": None, "situacao": "trancado"},
    ]
    assert [m["id"] for m in n.matriculas_pendentes(itens)] == [2, 3]


# ------------------------------ chamada ------------------------------

def test_frequencia_pela_formula():
    assert c.calcular_frequencia(0, 60) == 100.0
    assert c.calcular_frequencia(15, 60) == 75.0
    assert c.calcular_frequencia(4, 60) == 93.33
    assert c.calcular_frequencia(61, 60) == 0.0          # nunca negativa
    assert c.calcular_frequencia(10, None) is None       # sem carga horária
    assert c.calcular_frequencia(10, 0) is None


def test_data_futura_nao_vale():
    hoje = date(2026, 12, 5)
    c.validar_data_chamada(date(2026, 12, 5), hoje)
    c.validar_data_chamada(date(2026, 1, 1), hoje)
    e = erro(c.validar_data_chamada, date(2026, 12, 6), hoje)
    assert e.status_code == 422 and "futura" in e.detail


def test_hoje_em_brasilia_e_uma_data():
    assert isinstance(c.hoje_brasilia(), date)
