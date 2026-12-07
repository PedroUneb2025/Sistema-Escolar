import { useState, type FormEvent } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { api } from '../services/api';
import { getApiError } from '../services/apiError';

export function Senha({ modo }: { modo: 'recuperar' | 'redefinir' | 'alterar' }) {
  const [params] = useSearchParams();
  const [erro, setErro] = useState('');
  const [mensagem, setMensagem] = useState('');
  const [enviando, setEnviando] = useState(false);
  const recuperar = modo === 'recuperar';
  const alterar = modo === 'alterar';
  const token = params.get('token');
  async function enviar(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    setErro('');
    if (!recuperar && form.get('nova_senha') !== form.get('confirmacao')) {
      setErro('As senhas precisam ser iguais.');
      return;
    }
    setEnviando(true);
    try {
      if (recuperar) {
        await api.post('/auth/esqueci-senha', { email: form.get('email') });
        setMensagem('Se o e-mail estiver cadastrado, você receberá um link válido por 30 minutos.');
      } else {
        const dados = alterar ? { senha_atual: form.get('senha_atual') } : { token };
        await api.post(alterar ? '/auth/alterar-senha' : '/auth/redefinir-senha', { ...dados, nova_senha: form.get('nova_senha') });
        setMensagem('Senha atualizada com sucesso.');
      }
    } catch (err) { setErro(getApiError(err, 'Não foi possível concluir a solicitação.')); }
    finally { setEnviando(false); }
  }
  return <main className="login-panel"><div className="login-card">
    <h1>{recuperar ? 'Recuperar senha' : alterar ? 'Alterar senha' : 'Redefinir senha'}</h1>
    {mensagem ? <p role="status">{mensagem}</p> : modo === 'redefinir' && !token ? <p role="alert">Acesse o link de redefinição recebido por e-mail.</p> :
      <form onSubmit={enviar}>
        {recuperar && <label className="form-group">E-mail<input name="email" required type="email" autoComplete="email" /></label>}
        {alterar && <label className="form-group">Senha atual<input name="senha_atual" required type="password" autoComplete="current-password" /></label>}
        {!recuperar && <>{['nova_senha','confirmacao'].map((name,i) => <label key={name} className="form-group">{i ? 'Confirmar nova senha' : 'Nova senha (mínimo de 8 caracteres)'}<input type="password" name={name} required minLength={8} maxLength={128} autoComplete="new-password" /></label>)}</>}
        {erro && <p role="alert">{erro}</p>}
        <button className="primary-button" disabled={enviando}>{recuperar ? 'Enviar link' : 'Salvar senha'}</button>
      </form>}
    <Link to={alterar ? '/configuracoes' : '/login'}>{alterar ? 'Voltar para configurações' : 'Voltar para o login'}</Link>
  </div></main>;
}
