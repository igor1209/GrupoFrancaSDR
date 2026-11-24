// @vitest-environment jsdom
import {afterEach,expect,it,vi} from 'vitest';
import {api} from './api';

afterEach(()=>vi.unstubAllGlobals());

it('renews the page session after a server restart invalidates the CSRF token',async()=>{
  const expired=vi.fn();
  window.addEventListener('gf-session-expired',expired,{once:true});
  vi.stubGlobal('fetch',vi.fn(async()=>({status:403,ok:false,
    json:async()=>({error:'Sessão expirada. Atualize a página.'})})));
  await expect(api('/api/state')).rejects.toThrow('Sessão expirada');
  expect(expired).toHaveBeenCalledOnce();
});
