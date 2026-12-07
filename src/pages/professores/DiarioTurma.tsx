import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useLocation, useParams } from 'react-router-dom';
import { Icon } from '../../components/Icon';
import { LoadingSpinner } from '../../components/LoadingSpinner';
import { getApiError } from '../../services/apiError';
import {
  diarioService,
  type AlunoNaTurma,
  type ChamadaRead,
  type EncerramentoRead,
  type ResumoTurmaRead,
} from '../../services/diarioService';
import { turmaService } from '../../services/turmaService';
import type { Turma } from '../../types/turma';

type AbaDiario = 'chamada' | 'notas';

interface LinhaNotaLocal {
  nota1: string;
  nota2: string;
  nota3: string;
  notaFinal: number | null;
  frequencia: number | null;
  situacao: string;
  situacaoPrevista: string | null;
  salvando: boolean;
  sucesso: string;
  erro: string;
}

interface RegistroChamadaLocal {
  idMatriculaTurma: number;
  idAluno: number;
  matricula: string;
  nome: string;
  faltas: number;
  justificativa: string;
  frequencia: number | null;
}

function hojeISO(): string {
  const agora = new Date();
  const y = agora.getFullYear();
  const m = String(agora.getMonth() + 1).padStart(2, '0');
  const d = String(agora.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

function parseNota(valor: string): number | null {
  const limpo = valor.trim().replace(',', '.');
  if (!limpo) return null;
  const num = Number(limpo);
  return Number.isFinite(num) ? num : null;
}

function calcularMediaPrevista(n1: string, n2: string, n3: string): number | null {
  const notas = [parseNota(n1), parseNota(n2), parseNota(n3)].filter(
    (n): n is number => n !== null,
  );
  if (notas.length === 0) return null;
  const soma = notas.reduce((acc, n) => acc + n, 0);
  return Math.round((soma / notas.length) * 100) / 100;
}

function calcularSituacaoPrevistaLocal(
  media: number | null,
  frequencia: number | null,
): string | null {
  if (media === null || frequencia === null) return null;
  if (frequencia < 75) return 'reprovado_falta';
  if (media >= 7) return 'aprovado';
  return 'reprovado_nota';
}

function rotuloSituacao(situacao: string | null): { texto: string; classe: string } {
  switch (situacao) {
    case 'aprovado':
      return { texto: 'Aprovado', classe: 'badge-aprovado' };
    case 'reprovado_nota':
      return { texto: 'Reprovado por nota', classe: 'badge-reprovado' };
    case 'reprovado_falta':
      return { texto: 'Reprovado por falta', classe: 'badge-reprovado' };
    case 'trancado':
      return { texto: 'Trancado', classe: 'badge-recuperacao' };
    case 'matriculado':
      return { texto: 'Em curso', classe: 'badge-recuperacao' };
    default:
      return { texto: 'Indefinida', classe: 'badge-recuperacao' };
  }
}

export function DiarioTurma() {
  const { id } = useParams<{ id: string }>();
  const location = useLocation();
  const voltarPara = location.pathname.startsWith('/professor') ? '/professor/turmas' : '/turmas';

  const [aba, setAba] = useState<AbaDiario>('chamada');
  const [turma, setTurma] = useState<Turma | null>(null);
  const [carregandoTurma, setCarregandoTurma] = useState(true);
  const [erroTurma, setErroTurma] = useState('');

  // Estado da chamada (SCRUM-99)
  const [dataAula, setDataAula] = useState(hojeISO());
  const [chamada, setChamada] = useState<ChamadaRead | null>(null);
  const [conteudoMinistrado, setConteudoMinistrado] = useState('');
  const [registrosChamada, setRegistrosChamada] = useState<RegistroChamadaLocal[]>([]);
  const [carregandoChamada, setCarregandoChamada] = useState(false);
  const [salvandoChamada, setSalvandoChamada] = useState(false);
  const [erroChamada, setErroChamada] = useState('');
  const [sucessoChamada, setSucessoChamada] = useState('');

  // Estado de notas & resumo (SCRUM-102)
  const [alunos, setAlunos] = useState<AlunoNaTurma[]>([]);
  const [notasLocais, setNotasLocais] = useState<Record<number, LinhaNotaLocal>>({});
  const [resumo, setResumo] = useState<ResumoTurmaRead | null>(null);
  const [carregandoNotas, setCarregandoNotas] = useState(false);
  const [erroNotas, setErroNotas] = useState('');

  // Estado de encerramento (SCRUM-108)
  const [modalEncerrarAberto, setModalEncerrarAberto] = useState(false);
  const [encerrando, setEncerrando] = useState(false);
  const [erroEncerrar, setErroEncerrar] = useState('');
  const [resultadoEncerramento, setResultadoEncerramento] = useState<EncerramentoRead | null>(null);

  const turmaEncerrada = turma?.status === 'encerrada';
  const turmaSomenteLeitura = turma?.status === 'encerrada' || turma?.status === 'cancelada';

  const carregarTurma = useCallback(async () => {
    if (!id) return;
    setCarregandoTurma(true);
    setErroTurma('');
    try {
      const dados = await turmaService.obterPorId(id);
      setTurma(dados);
    } catch (err) {
      setErroTurma(getApiError(err, 'Não foi possível carregar os dados da turma.'));
    } finally {
      setCarregandoTurma(false);
    }
  }, [id]);

  const carregarChamada = useCallback(
    async (dataAlvo: string) => {
      if (!id || !dataAlvo) return;
      setCarregandoChamada(true);
      setErroChamada('');
      setSucessoChamada('');
      try {
        const res = await diarioService.obterChamada(id, dataAlvo);
        setChamada(res);
        setConteudoMinistrado(res.conteudoMinistrado ?? '');
        setRegistrosChamada(
          res.registros.map((r) => ({
            idMatriculaTurma: r.idMatriculaTurma,
            idAluno: r.idAluno,
            matricula: r.matricula,
            nome: r.nome,
            faltas: r.faltas,
            justificativa: r.justificativa ?? '',
            frequencia: r.frequencia,
          })),
        );
      } catch (err) {
        setErroChamada(getApiError(err, 'Não foi possível carregar a chamada para esta data.'));
      } finally {
        setCarregandoChamada(false);
      }
    },
    [id],
  );

  const carregarNotasEResumo = useCallback(async () => {
    if (!id) return;
    setCarregandoNotas(true);
    setErroNotas('');
    try {
      const [alunosRes, resumoRes] = await Promise.all([
        diarioService.listarAlunosTurma(id),
        diarioService.obterResumo(id),
      ]);
      setAlunos(alunosRes.alunos);
      setResumo(resumoRes);
      setNotasLocais((prev) => {
        const proximo: Record<number, LinhaNotaLocal> = {};
        for (const a of alunosRes.alunos) {
          const anterior = prev[a.id_matricula_turma];
          proximo[a.id_matricula_turma] = {
            nota1: anterior?.nota1 ?? '',
            nota2: anterior?.nota2 ?? '',
            nota3: anterior?.nota3 ?? '',
            notaFinal: a.nota_final,
            frequencia: a.frequencia,
            situacao: a.situacao,
            situacaoPrevista:
              anterior?.situacaoPrevista ??
              calcularSituacaoPrevistaLocal(a.nota_final, a.frequencia),
            salvando: false,
            sucesso: '',
            erro: '',
          };
        }
        return proximo;
      });
    } catch (err) {
      setErroNotas(getApiError(err, 'Não foi possível carregar as notas da turma.'));
    } finally {
      setCarregandoNotas(false);
    }
  }, [id]);

  useEffect(() => {
    void carregarTurma();
  }, [carregarTurma]);

  useEffect(() => {
    if (!id) return;
    void carregarChamada(dataAula);
  }, [id, dataAula, carregarChamada]);

  useEffect(() => {
    if (!id) return;
    void carregarNotasEResumo();
  }, [id, carregarNotasEResumo]);

  const dataEhFutura = useMemo(() => dataAula > hojeISO(), [dataAula]);

  async function handleSalvarChamada() {
    if (!id) return;
    if (dataEhFutura) {
      setErroChamada('Não é permitido registrar chamada para uma data futura.');
      return;
    }
    setSalvandoChamada(true);
    setErroChamada('');
    setSucessoChamada('');
    try {
      const res = await diarioService.salvarChamada(id, dataAula, {
        conteudoMinistrado: conteudoMinistrado.trim() || null,
        registros: registrosChamada.map((r) => ({
          idMatriculaTurma: r.idMatriculaTurma,
          faltas: Math.max(0, Number(r.faltas) || 0),
          justificativa: r.justificativa.trim() || null,
        })),
      });
      setChamada(res);
      setConteudoMinistrado(res.conteudoMinistrado ?? '');
      setRegistrosChamada(
        res.registros.map((r) => ({
          idMatriculaTurma: r.idMatriculaTurma,
          idAluno: r.idAluno,
          matricula: r.matricula,
          nome: r.nome,
          faltas: r.faltas,
          justificativa: r.justificativa ?? '',
          frequencia: r.frequencia,
        })),
      );
      setSucessoChamada(`Chamada de ${dataAula} salva com sucesso.`);
      void carregarNotasEResumo();
    } catch (err) {
      setErroChamada(getApiError(err, 'Não foi possível salvar a chamada.'));
    } finally {
      setSalvandoChamada(false);
    }
  }

  function atualizarCampoNota(
    idMatricula: number,
    campo: 'nota1' | 'nota2' | 'nota3',
    valor: string,
  ) {
    setNotasLocais((prev) => {
      const atual = prev[idMatricula];
      if (!atual) return prev;
      return {
        ...prev,
        [idMatricula]: {
          ...atual,
          [campo]: valor,
          erro: '',
          sucesso: '',
        },
      };
    });
  }

  async function handleSalvarNotaAluno(aluno: AlunoNaTurma) {
    if (!id) return;
    const linha = notasLocais[aluno.id_matricula_turma];
    if (!linha) return;

    const n1 = parseNota(linha.nota1);
    const n2 = parseNota(linha.nota2);
    const n3 = parseNota(linha.nota3);

    for (const [rotulo, val] of [
      ['Nota 1', n1],
      ['Nota 2', n2],
      ['Nota 3', n3],
    ] as const) {
      if (val !== null && (val < 0 || val > 10)) {
        setNotasLocais((prev) => ({
          ...prev,
          [aluno.id_matricula_turma]: {
            ...prev[aluno.id_matricula_turma],
            erro: `${rotulo} deve estar entre 0 e 10.`,
          },
        }));
        return;
      }
    }

    if (n1 === null && n2 === null && n3 === null) {
      setNotasLocais((prev) => ({
        ...prev,
        [aluno.id_matricula_turma]: {
          ...prev[aluno.id_matricula_turma],
          erro: 'Informe pelo menos uma nota (Nota 1, Nota 2 ou Nota 3) para salvar.',
        },
      }));
      return;
    }

    setNotasLocais((prev) => ({
      ...prev,
      [aluno.id_matricula_turma]: {
        ...prev[aluno.id_matricula_turma],
        salvando: true,
        erro: '',
        sucesso: '',
      },
    }));

    try {
      const payload: Record<string, number> = {};
      if (n1 !== null) payload.nota_1 = n1;
      if (n2 !== null) payload.nota_2 = n2;
      if (n3 !== null) payload.nota_3 = n3;

      const atualizado = await diarioService.lancarNota(id, aluno.id_matricula_turma, payload);
      setNotasLocais((prev) => ({
        ...prev,
        [aluno.id_matricula_turma]: {
          ...prev[aluno.id_matricula_turma],
          nota1: atualizado.nota_1 !== null ? String(atualizado.nota_1) : prev[aluno.id_matricula_turma].nota1,
          nota2: atualizado.nota_2 !== null ? String(atualizado.nota_2) : prev[aluno.id_matricula_turma].nota2,
          nota3: atualizado.nota_3 !== null ? String(atualizado.nota_3) : prev[aluno.id_matricula_turma].nota3,
          notaFinal: atualizado.nota_final,
          frequencia: atualizado.frequencia,
          situacao: atualizado.situacao,
          situacaoPrevista: atualizado.situacao_prevista,
          salvando: false,
          sucesso: 'Notas salvas',
          erro: '',
        },
      }));
      const resumoAtualizado = await diarioService.obterResumo(id);
      setResumo(resumoAtualizado);
    } catch (err) {
      setNotasLocais((prev) => ({
        ...prev,
        [aluno.id_matricula_turma]: {
          ...prev[aluno.id_matricula_turma],
          salvando: false,
          erro: getApiError(err, 'Erro ao lançar notas.'),
        },
      }));
    }
  }

  async function handleConfirmarEncerramento() {
    if (!id) return;
    setEncerrando(true);
    setErroEncerrar('');
    try {
      const res = await diarioService.encerrarTurma(id);
      setResultadoEncerramento(res);
      setModalEncerrarAberto(false);
      await Promise.all([carregarTurma(), carregarNotasEResumo()]);
    } catch (err) {
      setErroEncerrar(getApiError(err, 'Não foi possível encerrar a turma.'));
    } finally {
      setEncerrando(false);
    }
  }

  if (carregandoTurma) {
    return (
      <div className="loading-state-container">
        <LoadingSpinner />
        <p>Carregando diário da turma...</p>
      </div>
    );
  }

  if (erroTurma || !turma) {
    return (
      <section className="curriculo">
        <div role="alert" className="form-alert">
          <Icon name="alertTriangle" size={18} />
          <span>{erroTurma || 'Turma não encontrada.'}</span>
        </div>
        <Link to={voltarPara} className="secondary-button">
          Voltar
        </Link>
      </section>
    );
  }

  return (
    <section className="curriculo" aria-labelledby="diario-title">
      <div className="turma-form-header">
        <Link to={voltarPara} className="back-link">
          <Icon name="arrowLeft" size={18} />
          <span>Voltar para turmas</span>
        </Link>

        <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: '12px' }}>
          <div>
            <span className="section-label">Diário de Classe · {turma.semestre}</span>
            <h1 id="diario-title">
              {turma.codigo} — {turma.disciplina}
            </h1>
            <p className="text-muted">
              Docente: {turma.professor} · Status: <strong>{turma.status}</strong>
              {turma.cargaHoraria ? ` · Carga horária: ${turma.cargaHoraria}h` : ''}
            </p>
          </div>

          {turma.status === 'em andamento' && (
            <button
              type="button"
              className="primary-button"
              onClick={() => {
                setErroEncerrar('');
                setModalEncerrarAberto(true);
              }}
            >
              <Icon name="check" size={18} />
              <span>Encerrar turma</span>
            </button>
          )}
        </div>
      </div>

      {turmaEncerrada && (
        <div role="status" className="success-banner" style={{ marginBottom: '16px' }}>
          <Icon name="check" size={18} />
          <span>
            Esta turma está <strong>encerrada</strong>. Chamada e notas estão bloqueadas para edição.
          </span>
        </div>
      )}

      {resultadoEncerramento && (
        <div role="status" className="success-banner" style={{ marginBottom: '16px' }}>
          <Icon name="check" size={18} />
          <span>
            Turma encerrada por {resultadoEncerramento.encerradaPor}. Apuração:{' '}
            {resultadoEncerramento.contagem.aprovado ?? 0} aprovado(s),{' '}
            {resultadoEncerramento.contagem.reprovado_nota ?? 0} reprovado(s) por nota,{' '}
            {resultadoEncerramento.contagem.reprovado_falta ?? 0} reprovado(s) por falta.
          </span>
        </div>
      )}

      {/* Abas */}
      <div style={{ display: 'flex', gap: '8px', marginBottom: '16px' }} role="tablist">
        <button
          type="button"
          role="tab"
          aria-selected={aba === 'chamada'}
          className={aba === 'chamada' ? 'primary-button' : 'secondary-button'}
          onClick={() => setAba('chamada')}
        >
          Chamada e Frequência
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={aba === 'notas'}
          className={aba === 'notas' ? 'primary-button' : 'secondary-button'}
          onClick={() => setAba('notas')}
        >
          Notas e Média Final
        </button>
      </div>

      {aba === 'chamada' && (
        <div role="tabpanel" aria-label="Chamada e Frequência">
          <div className="curriculo-filters" style={{ alignItems: 'flex-end', marginBottom: '16px' }}>
            <label>
              Data da aula
              <input
                type="date"
                value={dataAula}
                max={hojeISO()}
                onChange={(e) => setDataAula(e.target.value)}
              />
            </label>
            <label style={{ flex: 1 }}>
              Conteúdo ministrado
              <input
                type="text"
                value={conteudoMinistrado}
                disabled={turmaSomenteLeitura}
                placeholder="Ex: Estruturas de repetição e vetores"
                onChange={(e) => setConteudoMinistrado(e.target.value)}
              />
            </label>
          </div>

          {dataEhFutura && (
            <div role="alert" className="form-alert" style={{ marginBottom: '12px' }}>
              <Icon name="alertTriangle" size={18} />
              <span>Não é permitido registrar chamada para uma data futura.</span>
            </div>
          )}

          {chamada?.aviso && (
            <div role="alert" className="form-alert" style={{ marginBottom: '12px' }}>
              <Icon name="alertTriangle" size={18} />
              <span>{chamada.aviso}</span>
            </div>
          )}

          {erroChamada && (
            <div role="alert" className="form-alert" style={{ marginBottom: '12px' }}>
              <Icon name="alertTriangle" size={18} />
              <span>{erroChamada}</span>
            </div>
          )}

          {sucessoChamada && (
            <div role="status" className="success-banner" style={{ marginBottom: '12px' }}>
              <Icon name="check" size={18} />
              <span>{sucessoChamada}</span>
            </div>
          )}

          {carregandoChamada ? (
            <p>Carregando lista de chamada...</p>
          ) : registrosChamada.length === 0 ? (
            <p>Nenhum aluno ativo matriculado nesta turma para chamada.</p>
          ) : (
            <>
              <div className="table-responsive-container">
                <table className="turmas-table" aria-label="Lista de chamada">
                  <thead>
                    <tr>
                      <th scope="col">Matrícula</th>
                      <th scope="col">Aluno</th>
                      <th scope="col">Faltas no dia</th>
                      <th scope="col">Justificativa</th>
                      <th scope="col">Frequência acumulada</th>
                    </tr>
                  </thead>
                  <tbody>
                    {registrosChamada.map((reg, idx) => (
                      <tr key={reg.idMatriculaTurma}>
                        <td>{reg.matricula}</td>
                        <td>{reg.nome}</td>
                        <td>
                          <input
                            type="number"
                            min={0}
                            max={20}
                            disabled={turmaSomenteLeitura}
                            aria-label={`Faltas de ${reg.nome}`}
                            value={reg.faltas}
                            onChange={(e) => {
                              const val = Math.max(0, Number(e.target.value) || 0);
                              setRegistrosChamada((prev) =>
                                prev.map((item, i) =>
                                  i === idx ? { ...item, faltas: val } : item,
                                ),
                              );
                            }}
                            style={{ width: '80px' }}
                          />
                        </td>
                        <td>
                          <input
                            type="text"
                            maxLength={255}
                            disabled={turmaSomenteLeitura}
                            aria-label={`Justificativa de ${reg.nome}`}
                            placeholder="Opcional"
                            value={reg.justificativa}
                            onChange={(e) => {
                              const val = e.target.value;
                              setRegistrosChamada((prev) =>
                                prev.map((item, i) =>
                                  i === idx ? { ...item, justificativa: val } : item,
                                ),
                              );
                            }}
                          />
                        </td>
                        <td>
                          {reg.frequencia !== null ? (
                            <span
                              className={`status-badge ${
                                reg.frequencia >= 75 ? 'badge-aprovado' : 'badge-reprovado'
                              }`}
                            >
                              {reg.frequencia.toFixed(1)}%
                            </span>
                          ) : (
                            '—'
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {!turmaSomenteLeitura && (
                <div className="form-actions" style={{ marginTop: '16px' }}>
                  <button
                    type="button"
                    className="primary-button"
                    disabled={salvandoChamada || dataEhFutura}
                    onClick={() => void handleSalvarChamada()}
                  >
                    <Icon name="check" size={18} />
                    <span>{salvandoChamada ? 'Salvando chamada...' : 'Salvar chamada'}</span>
                  </button>
                </div>
              )}
            </>
          )}
        </div>
      )}

      {aba === 'notas' && (
        <div role="tabpanel" aria-label="Notas e Média Final">
          {resumo && (
            <div className="summary-grid" style={{ marginBottom: '16px' }}>
              <article className="summary-card dashboard-card">
                <h3>Total de Alunos</h3>
                <strong className="summary-card__value">{resumo.totalAlunos}</strong>
              </article>
              <article className="summary-card dashboard-card highlight">
                <h3>Média da Turma</h3>
                <strong className="summary-card__value">
                  {resumo.mediaNotas !== null ? resumo.mediaNotas.toFixed(2) : '—'}
                </strong>
              </article>
              <article className="summary-card dashboard-card">
                <h3>Frequência Média</h3>
                <strong className="summary-card__value">
                  {resumo.frequenciaMedia !== null ? `${resumo.frequenciaMedia.toFixed(1)}%` : '—'}
                </strong>
              </article>
              <article className="summary-card dashboard-card">
                <h3>Previsão (Em Curso)</h3>
                <p style={{ fontSize: '0.9rem', margin: 0 }}>
                  Aprovados: <strong>{resumo.situacaoPrevista.aprovado ?? 0}</strong> · Rep. Nota:{' '}
                  <strong>{resumo.situacaoPrevista.reprovado_nota ?? 0}</strong> · Rep. Falta:{' '}
                  <strong>{resumo.situacaoPrevista.reprovado_falta ?? 0}</strong>
                </p>
              </article>
            </div>
          )}

          {erroNotas && (
            <div role="alert" className="form-alert" style={{ marginBottom: '12px' }}>
              <Icon name="alertTriangle" size={18} />
              <span>{erroNotas}</span>
            </div>
          )}

          {carregandoNotas ? (
            <p>Carregando notas dos alunos...</p>
          ) : alunos.length === 0 ? (
            <p>Nenhum aluno matriculado nesta turma.</p>
          ) : (
            <div className="table-responsive-container">
              <table className="turmas-table" aria-label="Tabela de notas dos alunos">
                <thead>
                  <tr>
                    <th scope="col">Matrícula</th>
                    <th scope="col">Aluno</th>
                    <th scope="col">Nota 1</th>
                    <th scope="col">Nota 2</th>
                    <th scope="col">Nota 3</th>
                    <th scope="col">Média</th>
                    <th scope="col">Frequência</th>
                    <th scope="col">Situação Prevista / Final</th>
                    {!turmaSomenteLeitura && <th scope="col">Ação</th>}
                  </tr>
                </thead>
                <tbody>
                  {alunos.map((aluno) => {
                    const linha = notasLocais[aluno.id_matricula_turma];
                    if (!linha) return null;

                    const mediaPreview = calcularMediaPrevista(
                      linha.nota1,
                      linha.nota2,
                      linha.nota3,
                    );
                    const mediaExibida = mediaPreview ?? linha.notaFinal;
                    const trancado = aluno.situacao === 'trancado';
                    const situacaoChave =
                      aluno.situacao === 'matriculado'
                        ? (linha.situacaoPrevista ??
                          calcularSituacaoPrevistaLocal(mediaExibida, linha.frequencia))
                        : aluno.situacao;
                    const badge = rotuloSituacao(situacaoChave);

                    return (
                      <tr key={aluno.id_matricula_turma}>
                        <td>{aluno.matricula}</td>
                        <td>
                          <div>{aluno.nome_completo}</div>
                          {linha.erro && (
                            <small role="alert" style={{ color: '#b91c1c', display: 'block' }}>
                              {linha.erro}
                            </small>
                          )}
                          {linha.sucesso && (
                            <small role="status" style={{ color: '#15803d', display: 'block' }}>
                              {linha.sucesso}
                            </small>
                          )}
                        </td>
                        <td>
                          <input
                            type="number"
                            min={0}
                            max={10}
                            step="0.1"
                            disabled={turmaSomenteLeitura || trancado}
                            aria-label={`Nota 1 de ${aluno.nome_completo}`}
                            value={linha.nota1}
                            onChange={(e) =>
                              atualizarCampoNota(aluno.id_matricula_turma, 'nota1', e.target.value)
                            }
                            style={{ width: '72px' }}
                          />
                        </td>
                        <td>
                          <input
                            type="number"
                            min={0}
                            max={10}
                            step="0.1"
                            disabled={turmaSomenteLeitura || trancado}
                            aria-label={`Nota 2 de ${aluno.nome_completo}`}
                            value={linha.nota2}
                            onChange={(e) =>
                              atualizarCampoNota(aluno.id_matricula_turma, 'nota2', e.target.value)
                            }
                            style={{ width: '72px' }}
                          />
                        </td>
                        <td>
                          <input
                            type="number"
                            min={0}
                            max={10}
                            step="0.1"
                            disabled={turmaSomenteLeitura || trancado}
                            aria-label={`Nota 3 de ${aluno.nome_completo}`}
                            value={linha.nota3}
                            onChange={(e) =>
                              atualizarCampoNota(aluno.id_matricula_turma, 'nota3', e.target.value)
                            }
                            style={{ width: '72px' }}
                          />
                        </td>
                        <td>
                          <strong>{mediaExibida !== null ? mediaExibida.toFixed(2) : '—'}</strong>
                        </td>
                        <td>
                          {linha.frequencia !== null ? `${linha.frequencia.toFixed(1)}%` : '—'}
                        </td>
                        <td>
                          <span className={`status-badge ${badge.classe}`}>{badge.texto}</span>
                        </td>
                        {!turmaSomenteLeitura && (
                          <td>
                            <button
                              type="button"
                              className="secondary-button"
                              disabled={linha.salvando || trancado}
                              onClick={() => void handleSalvarNotaAluno(aluno)}
                            >
                              {linha.salvando ? 'Salvando...' : 'Salvar'}
                            </button>
                          </td>
                        )}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Modal de confirmação de encerramento (SCRUM-108) */}
      {modalEncerrarAberto && (
        <div className="modal-backdrop" role="presentation">
          <div
            className="modal-card"
            role="dialog"
            aria-modal="true"
            aria-labelledby="modal-encerrar-titulo"
          >
            <h2 id="modal-encerrar-titulo">Confirmar encerramento da turma</h2>
            <p>
              Ao encerrar a turma <strong>{turma.codigo}</strong>, o sistema irá apurar e gravar a
              situação final de todos os alunos (aprovado com média &ge; 7,0 e frequência &ge; 75%;
              reprovado nos demais casos).
            </p>
            <p>
              <strong>Atenção:</strong> após o encerramento, chamada e notas não poderão mais ser
              alteradas.
            </p>

            {erroEncerrar && (
              <div role="alert" className="form-alert" style={{ marginBottom: '12px' }}>
                <Icon name="alertTriangle" size={18} />
                <span>{erroEncerrar}</span>
              </div>
            )}

            <div className="modal-actions">
              <button
                type="button"
                className="secondary-button"
                disabled={encerrando}
                onClick={() => setModalEncerrarAberto(false)}
              >
                Cancelar
              </button>
              <button
                type="button"
                className="primary-button"
                disabled={encerrando}
                onClick={() => void handleConfirmarEncerramento()}
              >
                {encerrando ? 'Encerrando...' : 'Confirmar encerramento'}
              </button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
