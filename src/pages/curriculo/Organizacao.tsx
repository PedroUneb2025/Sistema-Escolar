import { useState, type FormEvent } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useConsulta } from '../../hooks/useConsulta';
import { api } from '../../services/api';
import { getApiError } from '../../services/apiError';
import type { Professor } from '../../services/professorService';

interface Departamento { id_departamento: number; nome: string; sigla: string }
interface Periodo { id: number; codigo: string; dataInicio: string; dataFim: string; atual: boolean }
interface Oferta { id: number; cursoNome: string; periodo: string }

function useOperacao() {
  const [versao, atualizar] = useState(0);
  const [erro, setErro] = useState('');
  const [ocupado, setOcupado] = useState(false);
  async function executar(operacao: () => Promise<void>) {
    if (ocupado) return;
    setOcupado(true);
    setErro('');
    try { await operacao(); atualizar(v => v + 1); }
    catch (e) { setErro(getApiError(e, 'Falha ao concluir a operação.')); }
    finally { setOcupado(false); }
  }
  return { versao, erro, ocupado, executar };
}

export function Organizacao() {
  const op = useOperacao();
  const departamentos = useConsulta<Departamento[]>('/departamentos', op.versao, true);
  const periodos = useConsulta<Periodo[]>('/periodos', op.versao);
  const atual = useConsulta<{ codigo: string; origem: string }>('/periodos/atual', op.versao);
  const ofertas = useConsulta<Oferta[]>('/ofertas', op.versao);
  const [departamento, editarDepartamento] = useState<Departamento>();
  const [periodo, editarPeriodo] = useState<Periodo>();
  function salvar(e: FormEvent<HTMLFormElement>, recurso: 'departamentos' | 'periodos') {
    e.preventDefault();
    const form = e.currentTarget;
    const campos = new FormData(form);
    const dados: Record<string, string | boolean> = {};
    campos.forEach((valor, chave) => { dados[chave] = String(valor).trim(); });
    const id = recurso === 'departamentos' ? departamento?.id_departamento : periodo?.id;
    void op.executar(async () => {
      if (recurso === 'periodos') {
        dados.atual = campos.has('atual');
        if (dados.dataFim <= dados.dataInicio) throw new Error('A data final deve ser posterior à inicial.');
      }
      if (id) await api.put('/' + recurso + '/' + id, dados);
      else await api.post('/' + recurso, dados);
      if (recurso === 'departamentos') editarDepartamento(undefined);
      else editarPeriodo(undefined);
      form.reset();
    });
  }
  function excluir(url: string, nome: string) {
    if (window.confirm('Excluir ' + nome + '?')) void op.executar(async () => {
      await api.delete(url);
      if (url === '/departamentos/' + departamento?.id_departamento) editarDepartamento(undefined);
      if (url === '/periodos/' + periodo?.id) editarPeriodo(undefined);
    });
  }
  const erro = op.erro || departamentos.erro || periodos.erro || atual.erro || ofertas.erro;
  return <section className="curriculo"><h1>Organização acadêmica</h1>
    {erro && <p role="alert">{erro}</p>}
    <h2>Departamentos</h2>
    <form className="curriculo-form" key={'d' + departamento?.id_departamento} onSubmit={e => salvar(e, 'departamentos')}>
      <fieldset disabled={op.ocupado}><label>Nome<input name="nome" required maxLength={120} defaultValue={departamento?.nome} /></label>
      <label>Sigla<input name="sigla" required maxLength={20} defaultValue={departamento?.sigla} /></label>
      <button>{departamento ? 'Salvar departamento' : 'Criar departamento'}</button>
      {departamento && <button type="button" onClick={() => editarDepartamento(undefined)}>Cancelar edição</button>}</fieldset>
    </form>
    <ul>{departamentos.dados?.map(d => <li key={d.id_departamento}>{d.sigla} · {d.nome}{' '}
      <button disabled={op.ocupado} onClick={() => editarDepartamento(d)}>Editar</button>{' '}
      <button disabled={op.ocupado} onClick={() => excluir('/departamentos/' + d.id_departamento, d.nome)}>Excluir</button></li>)}</ul>
    <h2>Períodos letivos</h2>
    {atual.dados && <p>Período atual: {atual.dados.codigo} ({atual.dados.origem === 'calendario' ? 'calendário' : 'período marcado como atual'}).</p>}
    <form className="curriculo-form" key={'p' + periodo?.id} onSubmit={e => salvar(e, 'periodos')}>
      <fieldset disabled={op.ocupado}><label>Código<input name="codigo" required maxLength={20} defaultValue={periodo?.codigo} /></label>
      <label>Data inicial<input type="date" name="dataInicio" required defaultValue={periodo?.dataInicio} /></label>
      <label>Data final<input type="date" name="dataFim" required defaultValue={periodo?.dataFim} /></label>
      <label className="curriculo-checkbox"><input type="checkbox" name="atual" defaultChecked={periodo?.atual} />Definir como período atual</label>
      <button>{periodo ? 'Salvar período' : 'Criar período'}</button>
      {periodo && <button type="button" onClick={() => editarPeriodo(undefined)}>Cancelar edição</button>}</fieldset>
    </form>
    <ul>{periodos.dados?.map(p => <li key={p.id}>{p.codigo} · {p.dataInicio} a {p.dataFim}{' '}
      <button disabled={op.ocupado} onClick={() => void op.executar(async () => editarPeriodo((await api.get<Periodo>('/periodos/' + p.id)).data))}>Editar</button>{' '}
      <button disabled={op.ocupado} onClick={() => excluir('/periodos/' + p.id, p.codigo)}>Excluir</button></li>)}</ul>
    <h2>Ofertas</h2>
    <p><Link to="/ofertas">Abrir painel de Ofertas e Grade Semanal</Link></p>
    {ofertas.dados?.length === 0 && <p>Nenhuma oferta cadastrada.</p>}
    <ul>{ofertas.dados?.map(o => <li key={o.id}>{o.cursoNome} · {o.periodo}{' '}
      <Link to={'/ofertas/' + o.id}>Gerenciar oferta e grade</Link>{' '}
      <button disabled={op.ocupado} onClick={() => excluir('/ofertas/' + o.id, 'a oferta de ' + o.cursoNome)}>Excluir oferta</button></li>)}</ul>
  </section>;
}

export function Habilitacao() {
  const { id } = useParams();
  const url = '/disciplinas/' + id + '/professores';
  const op = useOperacao();
  const habilitados = useConsulta<Professor[]>(url, op.versao);
  const professores = useConsulta<Professor[]>('/professores', 0, true);
  const disponiveis = professores.dados?.filter(p => !habilitados.dados?.some(h => h.id_professor === p.id_professor));
  const erro = op.erro || habilitados.erro || professores.erro;
  return <section className="curriculo"><Link to="/curriculo/disciplinas">Voltar para disciplinas</Link>
    <h1>Professores habilitados</h1>{erro && <p role="alert">{erro}</p>}
    <form className="curriculo-form" onSubmit={e => {
      e.preventDefault();
      const id_professor = Number(new FormData(e.currentTarget).get('professor'));
      void op.executar(async () => { await api.post(url, { id_professor }); });
    }}><fieldset disabled={op.ocupado || !habilitados.dados || !disponiveis?.length}>
      <label>Professor<select required name="professor" defaultValue=""><option value="">Selecione</option>
        {disponiveis?.map(p => <option key={p.id_professor} value={p.id_professor}>{p.nome_completo} · {p.matricula_funcional}</option>)}</select></label>
      <button>Habilitar professor</button></fieldset></form>
    {habilitados.dados?.length === 0 && <p>Nenhum professor habilitado.</p>}
    <ul>{habilitados.dados?.map(p => <li key={p.id_professor}>{p.nome_completo}{' '}
      <button disabled={op.ocupado} onClick={() => {
        if (window.confirm('Remover a habilitação de ' + p.nome_completo + '?')) void op.executar(async () => { await api.delete(url + '/' + p.id_professor); });
      }}>Remover habilitação</button></li>)}</ul>
  </section>;
}
