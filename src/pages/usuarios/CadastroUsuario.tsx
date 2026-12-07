import { VinculoAcademico } from '../../components/VinculoAcademico';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { usuarioService } from '../../services/usuarioService';
import { getApiError } from '../../services/apiError';

export function CadastroUsuario({ tipo }: { tipo: 'aluno' | 'professor' }) {
  const navigate = useNavigate();
  const [erro, setErro] = useState('');
  const [sucesso, setSucesso] = useState('');
  const [enviando, setEnviando] = useState(false);
  const [dados, setDados] = useState<Record<string,string>>({});
  const aluno = tipo === 'aluno';
  const set = (key:string, value:string) => setDados(prev=>({...prev,[key]:value}));

  const enviar = async (e: React.FormEvent) => {
    e.preventDefault(); setErro(''); setSucesso('');
    if (!dados.email || !/^\S+@\S+\.\S+$/.test(dados.email)) { setErro('Informe um e-mail válido.'); return; }
    if ((dados.senha ?? '').length < 8) { setErro('A senha deve ter pelo menos 8 caracteres.'); return; }
    if ((dados.cpf ?? '').replace(/\D/g,'').length !== 11) { setErro('O CPF deve conter 11 dígitos.'); return; }
    if (!dados.nome_completo || dados.nome_completo.trim().length < 3) { setErro('Informe o nome completo (mínimo de 3 caracteres).'); return; }
    setEnviando(true);
    try {
      const form = new FormData(e.currentTarget as HTMLFormElement);
      const conta = { email: dados.email, senha: dados.senha, nome_completo: dados.nome_completo, cpf: dados.cpf };
      const criado = aluno
        ? await usuarioService.cadastrarAluno({ ...conta, data_nascimento: dados.data_nascimento, telefone: dados.telefone, id_curso: Number(form.get('id_curso')) || undefined })
        : await usuarioService.cadastrarProfessor({ ...conta, titulacao: dados.titulacao, id_departamento: Number(form.get('id_departamento')) || undefined });
      setSucesso(`Cadastro concluído. Matrícula: ${criado.matricula}`);
      setDados({});
    } catch (err) { setErro(getApiError(err, 'Não foi possível concluir o cadastro.')); }
    finally { setEnviando(false); }
  };
  const campo = (name:string, label:string, type='text', required=true) => <label className="form-group" key={name}>{label}<input type={type} required={required} value={dados[name]??''} onChange={e=>set(name,e.target.value)} /></label>;

  return <div className="turmas-list-page cadastro-usuario"><header className="page-header"><div><h1>Cadastrar {aluno?'aluno':'professor'}</h1><p className="text-muted">Preencha os dados para criar o cadastro e o acesso ao sistema.</p></div></header>
    {erro && <div className="form-alert" role="alert">{erro}</div>}{sucesso && <div className="success-banner" role="status">{sucesso}<button className="secondary-button" onClick={()=>navigate(aluno?'/alunos':'/professores')}>Ir para a lista</button></div>}
    {!sucesso && <form className="cadastro-form" onSubmit={enviar}>
      <fieldset>
        <legend>Dados {aluno ? 'do aluno' : 'do professor'}</legend>
        <div className="cadastro-campos">
          {campo('nome_completo', 'Nome completo')}
          <VinculoAcademico curso={aluno} />
          {campo('cpf', 'CPF')}
          {aluno ? campo('data_nascimento', 'Data de nascimento', 'date') : campo('titulacao', 'Titulação (opcional)', 'text', false)}
          {aluno && campo('telefone', 'Telefone (opcional)', 'tel', false)}
        </div>
      </fieldset>
      <fieldset>
        <legend>Acesso ao sistema</legend>
        <div className="cadastro-campos">
          {campo('email', 'E-mail', 'email')}
          {campo('senha', 'Senha', 'password')}
        </div>
      </fieldset>
      <div className="cadastro-acoes">
        <button type="button" className="secondary-button" disabled={enviando} onClick={() => navigate(aluno ? '/alunos' : '/professores')}>Voltar</button>
        <button type="submit" className="primary-button" disabled={enviando}>{enviando ? 'Salvando...' : 'Cadastrar'}</button>
      </div>
    </form>}
  </div>;
}
