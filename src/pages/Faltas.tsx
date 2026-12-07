import { useState } from 'react';
import { useConsulta } from '../hooks/useConsulta';

interface Detalhe {
  cargaHoraria: number | null;
  frequencia: number | null;
  totalFaltas: number;
  faltas: { data: string; faltas: number; justificativa: string | null }[];
}
export function Faltas({ id }: { id: number | string }) {
  const [aberto, setAberto] = useState(false);
  const { dados, erro } = useConsulta<Detalhe>(aberto ? `/academico/minhas-turmas/${id}/faltas` : null);
  return <><button type="button" aria-expanded={aberto} onClick={() => setAberto(!aberto)}>Detalhar faltas</button>
    {aberto && (erro ? <p role="alert">{erro}</p> : !dados ? <p>Carregando…</p> : <div>
      <p>{dados.totalFaltas} falta(s) · Carga horária: {dados.cargaHoraria ?? '—'} · Frequência: {dados.frequencia == null ? '—' : dados.frequencia + '%'}</p>
      <ul>{dados.faltas.map(f => <li key={f.data}>{f.data.split('-').reverse().join('/')} · {f.faltas} falta(s){f.justificativa && ' · ' + f.justificativa}</li>)}</ul>
    </div>)}</>;
}
