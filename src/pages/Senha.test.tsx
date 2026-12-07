import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, expect, it, vi } from 'vitest';
import { api } from '../services/api';
import { Senha } from './Senha';

afterEach(() => vi.restoreAllMocks());

it('solicita recuperação com confirmação neutra', async () => {
  const post = vi.spyOn(api, 'post').mockResolvedValue({ data: {} });
  const user = userEvent.setup();
  render(<MemoryRouter><Senha modo="recuperar" /></MemoryRouter>);
  await user.type(screen.getByLabelText('E-mail'), 'aluno@example.org');
  await user.click(screen.getByText('Enviar link'));
  expect(post).toHaveBeenCalledWith('/auth/esqueci-senha', { email: 'aluno@example.org' });
  expect(await screen.findByRole('status')).toHaveTextContent('Se o e-mail estiver cadastrado');
});

it('envia o token do link somente após confirmar a nova senha', async () => {
  const post = vi.spyOn(api, 'post').mockResolvedValue({ data: {} });
  const user = userEvent.setup();
  render(<MemoryRouter initialEntries={['/redefinir-senha?token=exemplo']}><Senha modo="redefinir" /></MemoryRouter>);
  await user.type(screen.getByLabelText(/^Nova senha/), 'nova-senha');
  const confirmar = screen.getByLabelText('Confirmar nova senha');
  await user.type(confirmar, 'outra-senha');
  await user.click(screen.getByText('Salvar senha'));
  expect(await screen.findByRole('alert')).toHaveTextContent('iguais');
  expect(post).not.toHaveBeenCalled();
  await user.clear(confirmar);
  await user.type(confirmar, 'nova-senha');
  await user.click(screen.getByText('Salvar senha'));
  expect(post).toHaveBeenCalledWith('/auth/redefinir-senha', { token: 'exemplo', nova_senha: 'nova-senha' });
});
