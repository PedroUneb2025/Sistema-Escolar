import { useConsulta } from '../hooks/useConsulta';

export function VinculoAcademico({ curso = false, inicial }: { curso?: boolean; inicial?: number | null }) {
  const campo = curso ? 'id_curso' : 'id_departamento';
  const { dados, erro } = useConsulta<{ id_curso?: number; id_departamento?: number; nome: string }[]>(curso ? '/cursos' : '/departamentos', 0, !curso);
  return <label>{curso ? 'Curso' : 'Departamento'} (opcional)
    <select name={campo} key={String(Boolean(dados))} defaultValue={inicial ?? ''} disabled={!dados}>
      <option value="">Sem vínculo</option>
      {Array.isArray(dados) && dados.map(item => <option key={item[campo]} value={item[campo]}>{item.nome}</option>)}
    </select>{erro && <small>{erro}</small>}
  </label>;
}
