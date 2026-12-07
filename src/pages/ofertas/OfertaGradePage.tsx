import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Icon } from '../../components/Icon';
import { LoadingSpinner } from '../../components/LoadingSpinner';
import { getApiError } from '../../services/apiError';
import {
  ofertaService,
  type AulaDaGrade,
  type CursoOpcao,
  type GradeRead,
  type OfertaRead,
  type PeriodoOpcao,
  type ProfessorDaOferta,
} from '../../services/ofertaService';
import { turmaService, type OpcoesTurma } from '../../services/turmaService';
import type { DiaSemana, EncontroWrite, NaturezaTurma, StatusTurma, Turma } from '../../types/turma';

const DIAS_SEMANA: DiaSemana[] = [
  'Segunda-feira',
  'Terça-feira',
  'Quarta-feira',
  'Quinta-feira',
  'Sexta-feira',
  'Sábado',
];

function novoEncontroPadrao(idSala = 0): EncontroWrite {
  return {
    diaSemana: 'Segunda-feira',
    horarioInicio: '08:00',
    horarioFim: '10:00',
    idSala,
  };
}

function transicoesValidas(atual: StatusTurma): StatusTurma[] {
  switch (atual) {
    case 'planejada':
      return ['planejada', 'aberta', 'cancelada'];
    case 'aberta':
      return ['aberta', 'em andamento', 'cancelada'];
    case 'em andamento':
    case 'fechada':
      return ['em andamento', 'cancelada'];
    case 'encerrada':
      return ['encerrada', 'cancelada'];
    case 'cancelada':
      return ['cancelada'];
    default:
      return [atual];
  }
}

export function OfertaGradePage() {
  const { id } = useParams<{ id?: string }>();

  const [ofertas, setOfertas] = useState<OfertaRead[]>([]);
  const [cursos, setCursos] = useState<CursoOpcao[]>([]);
  const [periodos, setPeriodos] = useState<PeriodoOpcao[]>([]);
  const [opcoesBase, setOpcoesBase] = useState<OpcoesTurma | null>(null);
  const [ofertaSelecionadaId, setOfertaSelecionadaId] = useState<number | null>(
    id ? Number(id) : null,
  );

  // Criar nova oferta
  const [novoIdCurso, setNovoIdCurso] = useState<number>(0);
  const [novoIdPeriodo, setNovoIdPeriodo] = useState<number>(0);
  const [criandoOferta, setCriandoOferta] = useState(false);

  // Dados da oferta selecionada
  const [materias, setMaterias] = useState<Turma[]>([]);
  const [grade, setGrade] = useState<GradeRead | null>(null);
  const [professoresOferta, setProfessoresOferta] = useState<ProfessorDaOferta[]>([]);
  const [incluirOutrosDeptos, setIncluirOutrosDeptos] = useState(false);

  // Carregamento e feedback global
  const [carregando, setCarregando] = useState(true);
  const [carregandoOferta, setCarregandoOferta] = useState(false);
  const [erro, setErro] = useState('');
  const [conflitoErro, setConflitoErro] = useState('');
  const [sucesso, setSucesso] = useState('');
  const [alertasSalvos, setAlertasSalvos] = useState<string[]>([]);

  // Formulário dinâmico de matéria na oferta (SCRUM-117 & SCRUM-120)
  const [codigo, setCodigo] = useState('');
  const [idDisciplina, setIdDisciplina] = useState<number>(0);
  const [semestreCurso, setSemestreCurso] = useState<number>(1);
  const [identificador, setIdentificador] = useState('A');
  const [natureza, setNatureza] = useState<NaturezaTurma>('obrigatoria');
  const [idProfessor, setIdProfessor] = useState<number>(0);
  const [vagas, setVagas] = useState<number>(40);
  const [statusInicial, setStatusInicial] = useState<StatusTurma>('planejada');
  const [encontros, setEncontros] = useState<EncontroWrite[]>([novoEncontroPadrao()]);
  const [salvandoMateria, setSalvandoMateria] = useState(false);
  const [alterandoStatusId, setAlterandoStatusId] = useState<string | null>(null);

  // Filtros da Grade Visual Semanal (SCRUM-135)
  const [filtroSemestreCurso, setFiltroSemestreCurso] = useState<string>('todos');
  const [filtroIdentificador, setFiltroIdentificador] = useState<string>('todos');

  const ofertaAtual = useMemo(
    () => ofertas.find((o) => o.id === ofertaSelecionadaId) ?? null,
    [ofertas, ofertaSelecionadaId],
  );

  const carregarBase = useCallback(async () => {
    setCarregando(true);
    setErro('');
    try {
      const [ofs, cur, per, opc] = await Promise.all([
        ofertaService.listarOfertas(),
        ofertaService.listarCursos(),
        ofertaService.listarPeriodos(),
        turmaService.opcoes(),
      ]);
      setOfertas(ofs);
      setCursos(cur);
      setPeriodos(per);
      setOpcoesBase(opc);
      if (!ofertaSelecionadaId && ofs.length > 0) {
        setOfertaSelecionadaId(ofs[0].id);
      }
    } catch (err) {
      setErro(getApiError(err, 'Não foi possível carregar os dados de ofertas e cursos.'));
    } finally {
      setCarregando(false);
    }
  }, [ofertaSelecionadaId]);

  const carregarDetalhesOferta = useCallback(async (idOferta: number, outros: boolean) => {
    setCarregandoOferta(true);
    setErro('');
    try {
      const [turmasRes, gradeRes, profsRes] = await Promise.all([
        turmaService.listar({ idOferta }),
        ofertaService.obterGrade(idOferta),
        ofertaService.listarProfessoresOferta(idOferta, outros),
      ]);
      setMaterias(turmasRes);
      setGrade(gradeRes);
      setProfessoresOferta(profsRes);
    } catch (err) {
      setErro(getApiError(err, 'Não foi possível carregar as matérias e a grade desta oferta.'));
    } finally {
      setCarregandoOferta(false);
    }
  }, []);

  useEffect(() => {
    void carregarBase();
  }, [carregarBase]);

  useEffect(() => {
    if (ofertaSelecionadaId) {
      void carregarDetalhesOferta(ofertaSelecionadaId, incluirOutrosDeptos);
    }
  }, [ofertaSelecionadaId, incluirOutrosDeptos, carregarDetalhesOferta]);

  async function handleCriarOferta(e: FormEvent) {
    e.preventDefault();
    if (!novoIdCurso || !novoIdPeriodo) {
      setErro('Selecione um curso e um período letivo para criar a oferta.');
      return;
    }
    setCriandoOferta(true);
    setErro('');
    setSucesso('');
    try {
      const criada = await ofertaService.criarOferta({
        idCurso: novoIdCurso,
        idPeriodo: novoIdPeriodo,
      });
      setOfertas((prev) => [criada, ...prev]);
      setOfertaSelecionadaId(criada.id);
      setSucesso(`Oferta criada para ${criada.cursoNome} (${criada.periodo}).`);
    } catch (err) {
      setErro(getApiError(err, 'Não foi possível criar a oferta.'));
    } finally {
      setCriandoOferta(false);
    }
  }

  async function handleAdicionarMateria(e: FormEvent) {
    e.preventDefault();
    if (!ofertaAtual) return;
    setErro('');
    setConflitoErro('');
    setSucesso('');
    setAlertasSalvos([]);

    if (!codigo.trim() || !idDisciplina || !idProfessor) {
      setErro('Preencha código, disciplina e professor responsável.');
      return;
    }
    if (encontros.some((enc) => !enc.idSala || enc.horarioFim <= enc.horarioInicio)) {
      setErro('Verifique os encontros: todos precisam de sala e horário final maior que o inicial.');
      return;
    }

    setSalvandoMateria(true);
    try {
      const primeiro = encontros[0];
      const criada = await turmaService.criar({
        codigo: codigo.trim(),
        idDisciplina,
        idProfessor,
        semestre: ofertaAtual.periodo,
        idOferta: ofertaAtual.id,
        semestreCurso,
        identificador: identificador.trim() || null,
        natureza,
        vagas,
        status: statusInicial,
        encontros,
        diaSemana: primeiro.diaSemana,
        horarioInicio: primeiro.horarioInicio,
        horarioFim: primeiro.horarioFim,
        idSala: primeiro.idSala,
      });
      setSucesso(`Matéria ${criada.codigo} adicionada à oferta.`);
      setAlertasSalvos(criada.alertas ?? []);
      setCodigo('');
      await carregarDetalhesOferta(ofertaAtual.id, incluirOutrosDeptos);
    } catch (err) {
      const msg = getApiError(err, 'Erro ao adicionar matéria na oferta.');
      if (
        msg.toLowerCase().includes('conflito') ||
        msg.toLowerCase().includes('choque') ||
        msg.toLowerCase().includes('sobrep')
      ) {
        setConflitoErro(msg);
      } else {
        setErro(msg);
      }
    } finally {
      setSalvandoMateria(false);
    }
  }

  async function handleAlterarStatusMateria(turma: Turma, novoStatus: StatusTurma) {
    if (!ofertaAtual || novoStatus === turma.status) return;
    setAlterandoStatusId(turma.id);
    setErro('');
    setConflitoErro('');
    setSucesso('');
    try {
      const atualizada = await turmaService.alterarStatus(turma.id, novoStatus);
      setSucesso(`Status de ${atualizada.codigo} alterado para "${atualizada.status}".`);
      setAlertasSalvos(atualizada.alertas ?? []);
      await carregarDetalhesOferta(ofertaAtual.id, incluirOutrosDeptos);
    } catch (err) {
      setErro(getApiError(err, 'Não foi possível alterar o status da matéria.'));
    } finally {
      setAlterandoStatusId(null);
    }
  }

  async function handleExcluirMateria(turma: Turma) {
    if (!ofertaAtual) return;
    if (!window.confirm(`Excluir a matéria ${turma.codigo} da oferta?`)) return;
    setErro('');
    try {
      await turmaService.excluir(turma.id);
      setSucesso(`Matéria ${turma.codigo} removida da oferta.`);
      await carregarDetalhesOferta(ofertaAtual.id, incluirOutrosDeptos);
    } catch (err) {
      setErro(getApiError(err, 'Não foi possível excluir a matéria.'));
    }
  }

  async function handleExcluirOfertaAtual() {
    if (!ofertaAtual) return;
    if (!window.confirm(`Excluir a oferta de ${ofertaAtual.cursoNome} (${ofertaAtual.periodo})?`)) {
      return;
    }
    setErro('');
    setSucesso('');
    try {
      await ofertaService.excluirOferta(ofertaAtual.id);
      const restantes = ofertas.filter((o) => o.id !== ofertaAtual.id);
      setOfertas(restantes);
      setOfertaSelecionadaId(restantes[0]?.id ?? null);
      setSucesso(`Oferta de ${ofertaAtual.cursoNome} (${ofertaAtual.periodo}) excluída.`);
    } catch (err) {
      setErro(getApiError(err, 'Não foi possível excluir a oferta.'));
    }
  }

  // Dados filtrados da grade semanal (SCRUM-135)
  const semestresGrade = useMemo(() => {
    if (!grade) return [];
    const set = new Set<number>();
    grade.aulas.forEach((a) => {
      if (a.semestreCurso !== null) set.add(a.semestreCurso);
    });
    return Array.from(set).sort((a, b) => a - b);
  }, [grade]);

  const identificadoresGrade = useMemo(() => {
    if (!grade) return [];
    const set = new Set<string>();
    grade.aulas.forEach((a) => {
      if (a.identificador) set.add(a.identificador);
    });
    return Array.from(set).sort();
  }, [grade]);

  const aulasFiltradasGrade = useMemo(() => {
    if (!grade) return [];
    return grade.aulas.filter((a) => {
      const matchSem =
        filtroSemestreCurso === 'todos' || String(a.semestreCurso ?? '') === filtroSemestreCurso;
      const matchId =
        filtroIdentificador === 'todos' || (a.identificador ?? '') === filtroIdentificador;
      return matchSem && matchId;
    });
  }, [grade, filtroSemestreCurso, filtroIdentificador]);

  const faixasHorario = useMemo(() => {
    const mapa = new Map<string, { inicio: string; fim: string }>();
    for (const aula of aulasFiltradasGrade) {
      const chave = `${aula.horarioInicio}-${aula.horarioFim}`;
      if (!mapa.has(chave)) {
        mapa.set(chave, { inicio: aula.horarioInicio, fim: aula.horarioFim });
      }
    }
    return Array.from(mapa.values()).sort((a, b) => a.inicio.localeCompare(b.inicio));
  }, [aulasFiltradasGrade]);

  const codigosEmChoque = useMemo(() => {
    const set = new Set<string>();
    if (!grade) return set;
    for (const c of grade.choques) {
      c.materias.forEach((m) => set.add(m));
    }
    return set;
  }, [grade]);

  function aulaTemChoque(aula: AulaDaGrade): boolean {
    if (!grade) return false;
    return grade.choques.some(
      (c) =>
        c.diaSemana === aula.diaSemana &&
        c.materias.includes(aula.codigo) &&
        aula.horarioInicio < c.horarioFim &&
        c.horarioInicio < aula.horarioFim,
    );
  }

  if (carregando) {
    return (
      <div className="loading-state-container">
        <LoadingSpinner />
        <p>Carregando módulo de ofertas e grade...</p>
      </div>
    );
  }

  return (
    <section className="curriculo" aria-labelledby="oferta-title">
      <div className="page-header">
        <div>
          <span className="section-label">Coordenação · Grade Curricular</span>
          <h1 id="oferta-title">Ofertas e Grade Semanal</h1>
          <p className="text-muted">
            Monte a oferta do curso por período, gerencie encontros, status e visualize choques e
            lotação na grade semanal.
          </p>
        </div>
        <Link to="/turmas" className="secondary-button">
          <Icon name="arrowLeft" size={16} />
          <span>Ir para Turmas</span>
        </Link>
      </div>

      {erro && (
        <div role="alert" className="form-alert" style={{ marginBottom: '12px' }}>
          <Icon name="alertTriangle" size={18} />
          <span>{erro}</span>
        </div>
      )}

      {conflitoErro && (
        <section
          className="conflict-alert"
          role="alert"
          data-testid="oferta-conflict-alert"
          style={{ marginBottom: '12px' }}
        >
          <div className="conflict-alert__icon-wrapper">
            <Icon name="alertTriangle" size={24} />
          </div>
          <div className="conflict-alert__body">
            <h3>Conflito Detectado</h3>
            <p>{conflitoErro}</p>
          </div>
          <button
            type="button"
            className="conflict-alert__close"
            onClick={() => setConflitoErro('')}
            aria-label="Fechar alerta de conflito"
          >
            <Icon name="close" size={16} />
          </button>
        </section>
      )}

      {sucesso && (
        <div role="status" className="success-banner" style={{ marginBottom: '12px' }}>
          <Icon name="check" size={18} />
          <span>{sucesso}</span>
        </div>
      )}

      {alertasSalvos.length > 0 && (
        <div role="status" className="conflict-alert" style={{ marginBottom: '12px' }}>
          <div className="conflict-alert__icon-wrapper">
            <Icon name="alertTriangle" size={20} />
          </div>
          <div className="conflict-alert__body">
            <strong>Alertas ao salvar matéria:</strong>
            <ul>
              {alertasSalvos.map((a, i) => (
                <li key={i}>{a}</li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {/* Seleção / Criação de Oferta */}
      <div className="curriculo-filters" style={{ marginBottom: '20px', flexWrap: 'wrap' }}>
        <label style={{ minWidth: '280px' }}>
          Oferta selecionada
          <select
            aria-label="Selecionar oferta"
            value={ofertaSelecionadaId ?? ''}
            onChange={(e) => setOfertaSelecionadaId(Number(e.target.value) || null)}
          >
            <option value="">Selecione uma oferta...</option>
            {ofertas.map((o) => (
              <option key={o.id} value={o.id}>
                {o.cursoNome} · {o.periodo} ({o.totalMaterias} matéria(s))
              </option>
            ))}
          </select>
        </label>

        {ofertaAtual && (
          <button
            type="button"
            className="action-button action-button--delete"
            onClick={() => void handleExcluirOfertaAtual()}
            style={{ alignSelf: 'flex-end' }}
          >
            Excluir oferta
          </button>
        )}

        <form
          onSubmit={(e) => void handleCriarOferta(e)}
          style={{ display: 'flex', gap: '8px', alignItems: 'flex-end', flexWrap: 'wrap' }}
        >
          <label>
            Novo curso
            <select
              aria-label="Curso para nova oferta"
              value={novoIdCurso}
              onChange={(e) => setNovoIdCurso(Number(e.target.value))}
            >
              <option value={0}>Selecione...</option>
              {cursos.map((c) => (
                <option key={c.id_curso} value={c.id_curso}>
                  {c.codigo} — {c.nome}
                </option>
              ))}
            </select>
          </label>
          <label>
            Período letivo
            <select
              aria-label="Período para nova oferta"
              value={novoIdPeriodo}
              onChange={(e) => setNovoIdPeriodo(Number(e.target.value))}
            >
              <option value={0}>Selecione...</option>
              {periodos.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.codigo} {p.atual ? '(Atual)' : ''}
                </option>
              ))}
            </select>
          </label>
          <button type="submit" className="secondary-button" disabled={criandoOferta}>
            {criandoOferta ? 'Criando...' : 'Criar oferta'}
          </button>
        </form>
      </div>

      {!ofertaAtual ? (
        <p>Selecione ou crie uma oferta de curso para gerenciar as matérias e visualizar a grade.</p>
      ) : (
        <>
          {/* Formulário dinâmico para adicionar matéria à oferta (SCRUM-117 + SCRUM-120) */}
          <section
            style={{
              border: '1px solid #e4e4e7',
              borderRadius: '10px',
              padding: '16px',
              marginBottom: '24px',
              background: '#ffffff',
            }}
          >
            <h2>
              Adicionar matéria em {ofertaAtual.cursoNome} ({ofertaAtual.periodo})
            </h2>
            <form onSubmit={(e) => void handleAdicionarMateria(e)}>
              <div className="form-grid form-grid--3">
                <div className="form-group">
                  <label htmlFor="oferta-disciplina">Disciplina</label>
                  <select
                    id="oferta-disciplina"
                    value={idDisciplina}
                    onChange={(e) => setIdDisciplina(Number(e.target.value))}
                  >
                    <option value={0}>Selecione...</option>
                    {opcoesBase?.disciplinas.map((d) => (
                      <option key={d.id_disciplina} value={d.id_disciplina}>
                        {d.codigo} — {d.nome}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="form-group">
                  <label htmlFor="oferta-codigo">Código da turma</label>
                  <input
                    id="oferta-codigo"
                    type="text"
                    placeholder="Ex: MAT101-A"
                    value={codigo}
                    onChange={(e) => setCodigo(e.target.value)}
                  />
                </div>

                <div className="form-group">
                  <label htmlFor="oferta-semestre-curso">Semestre do curso</label>
                  <input
                    id="oferta-semestre-curso"
                    type="number"
                    min={1}
                    max={14}
                    value={semestreCurso}
                    onChange={(e) => setSemestreCurso(Number(e.target.value) || 1)}
                  />
                </div>

                <div className="form-group">
                  <label htmlFor="oferta-identificador">Turma (grupo)</label>
                  <input
                    id="oferta-identificador"
                    type="text"
                    maxLength={30}
                    placeholder="Ex: A, B"
                    value={identificador}
                    onChange={(e) => setIdentificador(e.target.value)}
                  />
                </div>

                <div className="form-group">
                  <label htmlFor="oferta-natureza">Natureza</label>
                  <select
                    id="oferta-natureza"
                    value={natureza}
                    onChange={(e) => setNatureza(e.target.value as NaturezaTurma)}
                  >
                    <option value="obrigatoria">Obrigatória</option>
                    <option value="optativa">Optativa</option>
                  </select>
                </div>

                <div className="form-group">
                  <label htmlFor="oferta-vagas">Vagas</label>
                  <input
                    id="oferta-vagas"
                    type="number"
                    min={1}
                    max={200}
                    value={vagas}
                    onChange={(e) => setVagas(Number(e.target.value) || 1)}
                  />
                </div>

                <div className="form-group">
                  <label htmlFor="oferta-professor">Professor responsável</label>
                  <select
                    id="oferta-professor"
                    value={idProfessor}
                    onChange={(e) => setIdProfessor(Number(e.target.value))}
                  >
                    <option value={0}>Selecione...</option>
                    {professoresOferta.map((p) => (
                      <option key={p.idProfessor} value={p.idProfessor}>
                        {p.nome}
                        {p.departamento ? ` (${p.departamento})` : ''}
                        {p.doDepartamento === false ? ' [Outro depto]' : ''}
                      </option>
                    ))}
                  </select>
                  <label style={{ display: 'flex', gap: '6px', alignItems: 'center', marginTop: '6px', fontSize: '0.85rem' }}>
                    <input
                      type="checkbox"
                      checked={incluirOutrosDeptos}
                      onChange={(e) => setIncluirOutrosDeptos(e.target.checked)}
                    />
                    Incluir docentes de outros departamentos
                  </label>
                </div>

                <div className="form-group">
                  <label htmlFor="oferta-status">Status inicial</label>
                  <select
                    id="oferta-status"
                    value={statusInicial}
                    onChange={(e) => setStatusInicial(e.target.value as StatusTurma)}
                  >
                    <option value="planejada">Planejada</option>
                    <option value="aberta">Aberta</option>
                  </select>
                </div>
              </div>

              {/* Lista dinâmica de encontros (SCRUM-120) */}
              <div style={{ marginTop: '14px' }}>
                <strong>Encontros semanais</strong>
                {encontros.map((enc, idx) => (
                  <div
                    key={idx}
                    className="form-grid form-grid--3"
                    style={{ marginTop: '8px', alignItems: 'end' }}
                  >
                    <div className="form-group">
                      <label htmlFor={`of-dia-${idx}`}>Dia #{idx + 1}</label>
                      <select
                        id={`of-dia-${idx}`}
                        value={enc.diaSemana}
                        onChange={(e) =>
                          setEncontros((prev) =>
                            prev.map((item, i) =>
                              i === idx ? { ...item, diaSemana: e.target.value as DiaSemana } : item,
                            ),
                          )
                        }
                      >
                        {DIAS_SEMANA.map((d) => (
                          <option key={d} value={d}>
                            {d}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div className="form-group">
                      <label htmlFor={`of-ini-${idx}`}>Início / Fim</label>
                      <div style={{ display: 'flex', gap: '6px' }}>
                        <input
                          id={`of-ini-${idx}`}
                          type="time"
                          value={enc.horarioInicio}
                          onChange={(e) =>
                            setEncontros((prev) =>
                              prev.map((item, i) =>
                                i === idx ? { ...item, horarioInicio: e.target.value } : item,
                              ),
                            )
                          }
                        />
                        <input
                          type="time"
                          aria-label={`Término encontro ${idx + 1}`}
                          value={enc.horarioFim}
                          onChange={(e) =>
                            setEncontros((prev) =>
                              prev.map((item, i) =>
                                i === idx ? { ...item, horarioFim: e.target.value } : item,
                              ),
                            )
                          }
                        />
                      </div>
                    </div>
                    <div className="form-group">
                      <label htmlFor={`of-sala-${idx}`}>Sala #{idx + 1}</label>
                      <div style={{ display: 'flex', gap: '6px' }}>
                        <select
                          id={`of-sala-${idx}`}
                          value={enc.idSala}
                          onChange={(e) =>
                            setEncontros((prev) =>
                              prev.map((item, i) =>
                                i === idx ? { ...item, idSala: Number(e.target.value) } : item,
                              ),
                            )
                          }
                        >
                          <option value={0}>Selecione...</option>
                          {opcoesBase?.salas.map((s) => (
                            <option key={s.id_sala} value={s.id_sala}>
                              {s.codigo}
                            </option>
                          ))}
                        </select>
                        {encontros.length > 1 && (
                          <button
                            type="button"
                            className="action-button action-button--delete"
                            onClick={() =>
                              setEncontros((prev) => prev.filter((_, i) => i !== idx))
                            }
                          >
                            Remover
                          </button>
                        )}
                      </div>
                    </div>
                  </div>
                ))}

                <div style={{ marginTop: '10px', display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                  <button
                    type="button"
                    className="secondary-button"
                    onClick={() => setEncontros((prev) => [...prev, novoEncontroPadrao()])}
                  >
                    <Icon name="plus" size={16} />
                    <span>Adicionar encontro</span>
                  </button>
                  <button type="submit" className="primary-button" disabled={salvandoMateria}>
                    <Icon name="check" size={16} />
                    <span>{salvandoMateria ? 'Salvando...' : 'Adicionar à oferta'}</span>
                  </button>
                </div>
              </div>
            </form>
          </section>

          {/* Lista dinâmica das matérias da oferta (SCRUM-117 + SCRUM-123) */}
          <section style={{ marginBottom: '28px' }}>
            <h2>Matérias ofertadas ({materias.length})</h2>
            {carregandoOferta ? (
              <p>Carregando matérias e grade...</p>
            ) : materias.length === 0 ? (
              <p>Nenhuma matéria adicionada a esta oferta ainda.</p>
            ) : (
              <div className="table-responsive-container">
                <table className="turmas-table" aria-label="Matérias da oferta">
                  <thead>
                    <tr>
                      <th scope="col">Matéria / Grupo</th>
                      <th scope="col">Natureza</th>
                      <th scope="col">Professor</th>
                      <th scope="col">Encontros</th>
                      <th scope="col">Vagas</th>
                      <th scope="col">Status (Abrir/Transição)</th>
                      <th scope="col">Ações</th>
                    </tr>
                  </thead>
                  <tbody>
                    {materias.map((m) => (
                      <tr key={m.id}>
                        <td>
                          <strong>{m.codigo}</strong> — {m.disciplina}
                          <div style={{ fontSize: '0.82rem', color: '#52525b' }}>
                            {m.semestreCurso ? `${m.semestreCurso}º sem.` : ''}
                            {m.identificador ? ` · Turma ${m.identificador}` : ''}
                          </div>
                        </td>
                        <td>
                          <span
                            className={`status-badge ${
                              m.natureza === 'optativa' ? 'badge-recuperacao' : 'badge-aprovado'
                            }`}
                          >
                            {m.natureza === 'optativa' ? 'Optativa' : 'Obrigatória'}
                          </span>
                        </td>
                        <td>{m.professor}</td>
                        <td>
                          {m.encontros?.length ? (
                            m.encontros.map((e, i) => (
                              <div key={e.id ?? i} style={{ fontSize: '0.85rem' }}>
                                {e.diaSemana} {e.horarioInicio}–{e.horarioFim} ({e.sala})
                              </div>
                            ))
                          ) : (
                            'Sem horário'
                          )}
                        </td>
                        <td>
                          {m.vagasOcupadas} / {m.vagas}
                        </td>
                        <td>
                          <select
                            aria-label={`Status da matéria ${m.codigo}`}
                            value={m.status}
                            disabled={alterandoStatusId === m.id || m.status === 'cancelada'}
                            onChange={(e) =>
                              void handleAlterarStatusMateria(m, e.target.value as StatusTurma)
                            }
                          >
                            {transicoesValidas(m.status).map((st) => (
                              <option key={st} value={st}>
                                {st}
                              </option>
                            ))}
                          </select>
                        </td>
                        <td>
                          <div className="table-actions">
                            <Link to={`/turmas/${m.id}/editar`} className="action-button">
                              Editar
                            </Link>
                            <button
                              type="button"
                              className="action-button action-button--delete"
                              onClick={() => void handleExcluirMateria(m)}
                            >
                              Excluir
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          {/* Alertas da Grade: Choques, Buracos, Lotação (SCRUM-129 & SCRUM-132) */}
          {grade && grade.alertas.length > 0 && (
            <section
              className="conflict-alert"
              role="status"
              aria-label="Alertas da grade e lotação"
              style={{ marginBottom: '24px' }}
            >
              <div className="conflict-alert__icon-wrapper">
                <Icon name="alertTriangle" size={24} />
              </div>
              <div className="conflict-alert__body">
                <h3>Alertas da Grade e Lotação ({grade.alertas.length})</h3>
                <ul>
                  {grade.alertas.map((alerta, idx) => (
                    <li key={idx}>{alerta}</li>
                  ))}
                </ul>
              </div>
            </section>
          )}

          {/* Grade Visual Semanal (SCRUM-135) */}
          <section aria-labelledby="grade-semanal-titulo">
            <div
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                flexWrap: 'wrap',
                gap: '12px',
                marginBottom: '12px',
              }}
            >
              <div>
                <h2 id="grade-semanal-titulo">Grade Visual Semanal</h2>
                <div style={{ display: 'flex', gap: '12px', fontSize: '0.85rem', flexWrap: 'wrap' }}>
                  <span
                    style={{
                      background: '#FACC15',
                      color: '#18181B',
                      padding: '2px 8px',
                      borderRadius: '4px',
                      fontWeight: 600,
                    }}
                  >
                    Obrigatória
                  </span>
                  <span
                    style={{
                      background: '#e0f2fe',
                      color: '#0c4a6e',
                      padding: '2px 8px',
                      borderRadius: '4px',
                      fontWeight: 600,
                    }}
                  >
                    Optativa
                  </span>
                  <span
                    style={{
                      background: '#fee2e2',
                      color: '#991b1b',
                      padding: '2px 8px',
                      borderRadius: '4px',
                      fontWeight: 600,
                    }}
                  >
                    Conflito / Choque
                  </span>
                </div>
              </div>

              <div style={{ display: 'flex', gap: '8px' }}>
                <select
                  aria-label="Filtrar grade por semestre do curso"
                  value={filtroSemestreCurso}
                  onChange={(e) => setFiltroSemestreCurso(e.target.value)}
                >
                  <option value="todos">Todos os semestres do curso</option>
                  {semestresGrade.map((s) => (
                    <option key={s} value={String(s)}>
                      {s}º semestre
                    </option>
                  ))}
                </select>
                <select
                  aria-label="Filtrar grade por turma"
                  value={filtroIdentificador}
                  onChange={(e) => setFiltroIdentificador(e.target.value)}
                >
                  <option value="todos">Todas as turmas</option>
                  {identificadoresGrade.map((idTurma) => (
                    <option key={idTurma} value={idTurma}>
                      Turma {idTurma}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {faixasHorario.length === 0 ? (
              <p>Nenhuma aula alocada com horário para exibir na grade semanal.</p>
            ) : (
              <div className="table-responsive-container">
                <table className="turmas-table" aria-label="Tabela semanal da grade">
                  <thead>
                    <tr>
                      <th scope="col">Horário</th>
                      {DIAS_SEMANA.map((dia) => (
                        <th key={dia} scope="col">
                          {dia}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {faixasHorario.map((faixa) => (
                      <tr key={`${faixa.inicio}-${faixa.fim}`}>
                        <td>
                          <strong>
                            {faixa.inicio} – {faixa.fim}
                          </strong>
                        </td>
                        {DIAS_SEMANA.map((dia) => {
                          const celulas = aulasFiltradasGrade.filter(
                            (a) =>
                              a.diaSemana === dia &&
                              a.horarioInicio === faixa.inicio &&
                              a.horarioFim === faixa.fim,
                          );
                          return (
                            <td key={dia} style={{ verticalAlign: 'top', minWidth: '150px' }}>
                              {celulas.length === 0 ? (
                                <span style={{ color: '#a1a1aa' }}>—</span>
                              ) : (
                                <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                                  {celulas.map((aula, idx) => {
                                    const conflito =
                                      aulaTemChoque(aula) ||
                                      (celulas.length > 1 && codigosEmChoque.has(aula.codigo));
                                    const ehOptativa = aula.natureza === 'optativa';
                                    const bg = conflito
                                      ? '#fee2e2'
                                      : ehOptativa
                                        ? '#e0f2fe'
                                        : '#FACC15';
                                    const fg = conflito
                                      ? '#991b1b'
                                      : ehOptativa
                                        ? '#0c4a6e'
                                        : '#18181B';
                                    const border = conflito
                                      ? '2px solid #dc2626'
                                      : ehOptativa
                                        ? '1px solid #0284c7'
                                        : '1px solid #D97706';

                                    return (
                                      <div
                                        key={`${aula.idTurma}-${idx}`}
                                        data-testid={`grade-celula-${aula.codigo}`}
                                        style={{
                                          backgroundColor: bg,
                                          color: fg,
                                          border,
                                          borderRadius: '6px',
                                          padding: '6px 8px',
                                          fontSize: '0.8rem',
                                        }}
                                      >
                                        <div style={{ fontWeight: 700 }}>
                                          {aula.codigo} {conflito ? '⚠️ Choque' : ''}
                                        </div>
                                        <div>{aula.disciplina}</div>
                                        <div>
                                          {aula.sala} · {aula.professor}
                                        </div>
                                        <div>
                                          {ehOptativa ? 'Optativa' : 'Obrigatória'} ·{' '}
                                          {aula.vagasOcupadas}/{aula.vagas} vagas
                                        </div>
                                        {aula.alertas.length > 0 && (
                                          <div style={{ fontWeight: 700, marginTop: '2px' }}>
                                            {aula.alertas.join(' ')}
                                          </div>
                                        )}
                                      </div>
                                    );
                                  })}
                                </div>
                              )}
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </section>
  );
}
