import { useState } from 'react';
import { Link } from 'react-router-dom';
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

  return (
    <section className="curriculo">
      <h1>Minhas turmas</h1>
      {perfil.erro && <p role="alert">{perfil.erro}</p>}
      {perfil.dados && (
        <p>
          {perfil.dados.nome_completo} · Matrícula {perfil.dados.matricula_funcional}
          {perfil.dados.titulacao ? ` · ${perfil.dados.titulacao}` : ''}
        </p>
      )}
      <div className="curriculo-filters">
        <label>
          Semestre
          <input value={semestre} onChange={(e) => setSemestre(e.target.value)} placeholder="2026.2" />
        </label>
        <label>
          Situação
          <select value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">Todas</option>
            {['planejada', 'aberta', 'em andamento', 'encerrada', 'cancelada'].map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </label>
      </div>
      {turmas.erro ? (
        <p role="alert">{turmas.erro}</p>
      ) : !turmas.dados ? (
        <p>Carregando turmas…</p>
      ) : !turmas.dados.length ? (
        <p>Nenhuma turma encontrada.</p>
      ) : (
        <div className="table-responsive-container">
          <table className="turmas-table" aria-label="Minhas turmas">
            <thead>
              <tr>
                <th scope="col">Código / Disciplina</th>
                <th scope="col">Semestre</th>
                <th scope="col">Horários</th>
                <th scope="col">Vagas</th>
                <th scope="col">Situação</th>
                <th scope="col">Ações</th>
              </tr>
            </thead>
            <tbody>
              {turmas.dados.map((t) => (
                <tr key={t.id}>
                  <td>
                    <strong>{t.codigo}</strong> — {t.disciplina}
                  </td>
                  <td>{t.semestre}</td>
                  <td>
                    {t.encontros?.length ? (
                      t.encontros.map((e, i) => (
                        <div key={e.id ?? i}>
                          {e.diaSemana} {e.horarioInicio}–{e.horarioFim} ({e.sala})
                        </div>
                      ))
                    ) : t.diaSemana ? (
                      `${t.diaSemana} ${t.horarioInicio}–${t.horarioFim} (${t.sala})`
                    ) : (
                      'Sem horário definido'
                    )}
                  </td>
                  <td>
                    {t.vagasOcupadas} / {t.vagas}
                  </td>
                  <td>
                    <span className="status-badge">{t.status}</span>
                  </td>
                  <td>
                    <Link className="primary-button" to={`/professor/turmas/${t.id}`}>
                      Diário (Chamada e Notas)
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
