// @vitest-environment jsdom
import React from 'react';
import {afterEach,expect,it,vi} from 'vitest';
import {cleanup,render,screen} from '@testing-library/react';
import {LuizaLive} from './LuizaLive';

afterEach(()=>{cleanup();vi.restoreAllMocks();});

it('offers a single way to talk to Luiza and no legacy browser voice test',()=>{
  render(<LuizaLive keyStatus="configurada"/>);
  expect(screen.getAllByRole('button',{name:/conversa com a Luiza/i})).toHaveLength(2);
  expect(screen.queryByText(/Testar voz no navegador/i)).toBeNull();
  expect(screen.queryByRole('button',{name:/Iniciar teste de voz/i})).toBeNull();
  expect((screen.getByRole('button',{name:'Iniciar conversa com a Luiza'}) as HTMLButtonElement).disabled).toBe(false);
});

it('disables the conversation and explains why when the server key is missing',()=>{
  render(<LuizaLive keyStatus="ausente"/>);
  expect((screen.getByRole('button',{name:'Iniciar conversa com a Luiza'}) as HTMLButtonElement).disabled).toBe(true);
  expect(screen.getByText(/Configure a chave no processo do servidor/)).toBeTruthy();
});
