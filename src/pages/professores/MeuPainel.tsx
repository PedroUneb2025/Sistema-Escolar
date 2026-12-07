import { useState } from 'react';
import { useConsulta } from '../../hooks/useConsulta';
import type { Turma } from '../../types/turma';

export function MeuPainel() {
  const [semestre, setSemestre] = useState('');
  const [status, setStatus] = useState('');
  const params = new URLSearchParams();
  if (semestre.trim()) params.set('semestre', semestre.trim());
  if (status) params.set('status', status);
  const perfil = useConsulta<{ nome_completo: string; matricula_funcional: string; titulacao?: string }>('/professores/me');
  const turmas = useConsulta<Turma[]>('/professores/me/turmas?' + params);
  return <section className="curriculo"><h1>Minhas turmas</h1>
    {perfil.erro && <p role="alert">{perfil.erro}</p>}
    {perfil.dados && <p>{perfil.dados.nome_completo} · Matrícula {perfil.dados.matricula_funcional} · {perfil.dados.titulacao}</p>}
    <div className="curriculo-filters"><label>Semestre<input value={semestre} onChange={e => setSemestre(e.target.value)} placeholder="2026.2" /></label>
    <label>Situação<select value={status} onChange={e => setStatus(e.target.value)}><option value="">Todas</option>{['planejada','aberta','em andamento','encerrada','cancelada'].map(s => <option key={s}>{s}</option>)}</select></label></div>
    {turmas.erro ? <p role="alert">{turmas.erro}</p> : !turmas.dados ? <p>Carregando turmas…</p> : !turmas.dados.length ? <p>Nenhuma turma encontrada.</p> :
      <ul>{turmas.dados.map(t => <li key={t.id}>{t.codigo} · {t.disciplina} · {t.semestre} · {t.status}</li>)}</ul>}
  </section>;
}
