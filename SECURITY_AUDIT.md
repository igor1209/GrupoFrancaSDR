# Auditoria de segurança local — 2026-11-19

## Escopo, inventário e evidência

Revisão feita somente nesta pasta, sem chamadas, mensagens, Twilio, nuvem ou leitura de segredos. Frontend React/TypeScript/Vite em `frontend/src`, assets em `frontend/public`, build em `frontend/dist`; FastAPI em `backend/main.py`; dados comerciais em `backend/core.py`, `backend/commercial.py`, `backend/workspace.py`; contas e autorização em `backend/team.py`; voz em `backend/voice`; integrações em `backend/google_accounts.py` e `backend/whatsapp.py`; testes em `backend/tests` e `frontend/src/*.test.tsx`. Inicialização Linux: `python3 iniciar.py`. O processo escuta apenas `127.0.0.1:8780`.

O banco implementado é **SQLite** (`GF_SDR_DATA_DIR/sdr.sqlite3`, ou pasta local padrão do usuário). Não há driver PostgreSQL, Alembic, multiempresa, administrador separado, cadastro público nem recuperação de senha por e-mail. Os papéis reais são `manager` e `seller`. O código contém scripts Windows legados, que não foram executados nem removidos. A voz já funcionava; os testes de regressão foram adicionados antes das duas verificações de sessão no WebSocket. Captura, reprodução, áudio PCM, VAD e conversa não foram alterados.

Backup anterior às mudanças: `backup_local/seguranca_20261119_022018/fontes_antes.tar.gz`, com `MANIFESTO.json` e SHA-256. Inclui 92 arquivos de fonte e configuração de exemplo, **sem banco, credenciais, chave MFA ou `.env`**. O backup não substitui um backup recuperável dos dados. Nenhum banco existente foi apagado ou migrado manualmente durante esta auditoria.

## Modelo de ameaça e matriz de acesso

Referência: OWASP Top 10 (controle de acesso, falhas criptográficas, injeção, configuração insegura, componentes vulneráveis, falhas de autenticação e logging), OWASP API Security Top 10 (BOLA, BFLA, consumo irrestrito, SSRF), ASVS (autenticação, sessão, validação e acesso), menor privilégio e LGPD. Ativos: credenciais, cookies, dados pessoais de leads, mensagens, agenda, informações comerciais, chave OpenAI e áudio privado. Ameaças relevantes: roubo/replay de sessão, força bruta, CSRF/XSS, IDOR, SQLi, abuso de API/IA, vazamento em logs/backups e indisponibilidade.

| Recurso | Administrador | Gerente (`manager`) | Vendedor (`seller`) |
|---|---|---|---|
| Usuários e permissões | Inexistente | Gerencia vendedores | Sem acesso |
| Configurações globais | Inexistente | Permitido | Negado |
| Leads/contatos/agenda | Inexistente | Carteira total desta instalação | Só registros atribuídos e ações concedidas |
| Logs/segurança | Inexistente | Não há consulta dedicada | Negado |
| Voz pelo navegador | Inexistente | Sessão autenticada | Conforme permissão existente |

Não existe coluna `tenant_id` nem isolamento entre organizações. Portanto, **não é seguro usar uma única instância/banco para organizações diferentes**. A autorização atual é aplicada no backend por ação (`authorize`) e por objeto (`require_lead`, `scoped_state`); não se deve interpretar ocultação de menus como controle de acesso.

## Achados e correções

| Risco | Achado | Correção/evidência |
|---|---|---|
| Alto | Senhas novas usavam scrypt legado e não Argon2id | `backend/team.py` passa a criar hashes Argon2id; hashes scrypt existentes são aceitos e migrados no login. `argon2-cffi` fixado em `requirements.txt`. Senhas não são registradas. Teste de migração e senha incorreta passou. |
| Alto | Gerente não tinha MFA | TOTP em `backend/mfa.py`, segredo cifrado com AES-GCM e chave separada `private/mfa.key` (0600, ignorada), desafios de 5 min/5 tentativas, códigos de recuperação com hash e uso único, proteção contra reaproveitamento do passo TOTP, troca mediante senha e TOTP ou código de recuperação. Em início pelo `iniciar.py`, MFA é obrigatório ao gerente; o primeiro login pede cadastro. Sem chave, a proteção não está ativa em outro modo de execução — risco residual. |
| Alto | Sessão só tinha limite absoluto de 12 h | Limite de inatividade de 30 min, hash do token no banco, renovação de atividade, inventário de sessões com navegador e último acesso, revogação individual e invalidação após senha, desativação ou mudança de permissão. Cookie HttpOnly/SameSite Strict, Secure apenas em HTTPS. Testes de expiração e revogação passaram. |
| Médio | Falhas de autenticação/limites por IP eram insuficientes | Mantido bloqueio persistente existente por conta/IP; adicionado teto por IP e operação, 429/Retry-After. O teto em memória não é distribuído nem substitui limite no proxy. Logs estruturados em `diagnostics/security.log` giram a 2 MB (4 arquivos), com permissão 0600, evento e hash curto do IP; não incluem corpo, senha, cookie, token ou chave. |
| Médio | Respostas antecipadas não tinham todos os headers | Middleware externo aplica CSP específica do app/voz, `X-Frame-Options`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`, request ID e HSTS apenas em HTTPS não local. Origem/Referer de POST são conferidos, JSON e tamanho máximo de 1,2 MB exigidos. Não há CORS `*`. Testes de headers, origem, conteúdo e tamanho passaram. |
| Baixo | Não havia sonda local simples de disponibilidade | `/healthz` faz `SELECT 1` no SQLite em modo somente leitura e retorna apenas `ok` ou `unavailable`, sem caminho do banco ou dados comerciais. Não monitora fila, CPU, memória ou custo. |
| Médio | SQL dinâmico em `GrowthService.sent` confiava nas chaves de plano persistido | Colunas de perfil e lead agora só podem vir de listas explícitas. Consultas de login usam parâmetros; payloads SQLi foram tratados como dados e tabela preservada. A auditoria não prova ausência de SQLi em cada rota restante. |
| Alto | Startup copiava chave privada da agenda para junto do backup SQLite | A cópia automática da chave foi removida. Backup SQLite criado no startup recebe modo 0600 e pasta 0700. Backups antigos não foram removidos; verificar sua retenção e criptografia antes de produção. |
| Médio | Segredos/artefatos poderiam ser incluídos em futuras publicações | `.gitignore` exclui `.env`, bancos, chaves, diretórios privados, backups, logs, builds e dependências. O código da chave MFA só carrega arquivo local ou variável de ambiente; não serializa a chave para o navegador. A instalação não é um repositório Git válido neste diretório, portanto não houve varredura de histórico Git. |

## Controles existentes preservados

FastAPI usa host local fixo, token anti-CSRF em `X-SDR-Token`, checagem de Origin, cookie de sessão HttpOnly, autorização por ação/objeto, consultas SQLite parametrizadas em rotas principais, verificação de assinatura e idempotência nos fluxos de webhook existentes e separação da voz de navegador da telefonia. A voz só recebeu a exigência de sessão não expirada/MFA na abertura do WebSocket. Nenhuma operação externa foi executada nesta auditoria.

## Testes e limites da evidência

Executar da raiz:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -p no:cacheprovider -q backend/tests
cd frontend
npm test -- --silent --testTimeout=15000
npm run build
```

Resultados: backend **243 testes + 52 subtestes passaram** após o ajuste de recuperação de MFA; depois da inclusão da sonda `/healthz`, segurança/voz **42 testes + 7 subtestes passaram** e testes de interface relacionados **5 passaram**. Na suíte frontend, **59 testes em 9 arquivos passaram**. Build Vite e `tsc --noEmit` passaram após a alteração final do frontend. `npm audit --offline --json` verificou 165 dependências do lockfile e informou 0 vulnerabilidades conhecidas no cache local; isso não substitui consulta atualizada. A análise sintática de 40 arquivos Python passou. Testes cobrem Argon2, migração scrypt, MFA, replay, recuperação, sessão, limites, cabeçalhos, CSRF/Origin, SQLi no login, backup sem chave privada e regressão da abertura da voz. Não houve teste pago de áudio com a API OpenAI nem teste de navegador físico/microfone neste ciclo. Não afirmar cobertura total de OWASP apenas com esta suíte.

## Migração e recuperação

Não há Alembic. `TeamStore` adiciona colunas de sessão e tabelas MFA de modo aditivo; o startup existente cria backup SQLite antes de abrir `WorkspaceStore`. Faça manutenção com o processo parado. Antes de upgrade, copie o banco usando a API de backup do SQLite para um volume protegido; confira `PRAGMA integrity_check`; proteja a cópia com criptografia do volume ou ferramenta de backup reconhecida e mantenha a chave em local separado. Faça backup separado e cifrado da chave MFA e das credenciais de integração. Teste a restauração em diretório isolado antes de trocar o banco ativo. Se a migração falhar, pare o serviço, restaure o banco e o código da versão anterior juntos, confira integridade e permissões, e só então reinicie. Não há downgrade automático testado. Sem a mesma chave MFA, segredos TOTP armazenados não podem ser abertos; usuários precisarão de recuperação administrativa. Backups antigos podem conter chave Google ao lado do banco; revisar manualmente, sem apagá-los às cegas.

RPO/RTO e retenção precisam ser acordados pelo responsável pela operação antes da produção. O backup atual é apenas anterior ao startup, local e sem criptografia própria; não equivale a backup automático versionado fora do equipamento. A estratégia para PostgreSQL, migrações e restauração deve ser desenvolvida e testada separadamente.

## Implantação local e produção

Em Kali/Linux, da raiz, com dependências Python/npm **já instaladas**: `cd frontend && npm run build && cd .. && python3 iniciar.py`. Acesse `http://127.0.0.1:8780`. O arquivo `private/mfa.key` foi gerado localmente uma vez; **não o imprima, copie para frontend nem recrie após cadastro de MFA**. A chave OpenAI continua exclusivamente no processo backend segundo a configuração local de voz existente. O primeiro login do gerente após iniciar com `iniciar.py` exige vincular aplicativo TOTP e guardar os códigos de recuperação.

No Linux, se a chave de voz não estiver no ambiente do novo processo, execute `python3 configurar_voz_linux.py` em um terminal interativo e cole a chave no prompt oculto. Isso grava `private/openai.key` com permissão 0600; `iniciar.py` carrega esse arquivo no backend em reinícios futuros, dando prioridade à variável de ambiente. O script não imprime o valor. O arquivo é ignorado por `.gitignore`, não entra no build e não foi criado nesta auditoria porque o operador precisa fornecer a chave privada. `python3 verificar_config_voz.py` mostra apenas `configurada` ou `ausente` no processo ativo. A rota de teste no navegador permanece independente de Twilio.

Produção requer trabalho adicional: proxy HTTPS com certificado válido, redirecionamento HTTP→HTTPS, domínio de host/origem explicitamente configurado e CSP/WS adaptada ao domínio, cookie Secure, firewall, armazenamento criptografado, logs com retenção, backup externo cifrado e secret manager. O app está limitado a hosts locais; não está pronto para publicar apenas trocando `uvicorn --host`. HSTS só é enviado quando a requisição chega ao app como HTTPS e host não local. Não enviar chave ou cookie em URL.

Na verificação, `127.0.0.1:8780` ainda era servido por um processo `python3 iniciar.py` iniciado antes destas alterações. As rotas `/` e `/voice-capture.js` responderam 200 e seus bytes correspondiam exatamente aos arquivos locais de build/fonte, porém a resposta ainda não continha a nova CSP. Portanto, o novo backend **não foi validado como processo ativo em 8780**; ele precisa ser reiniciado pelo operador no terminal que conserva a configuração privada da voz. Não interrompemos o processo: o startup existente pode restaurar conexões de WhatsApp e iniciar trabalho pendente, ações externas proibidas nesta auditoria. Após reiniciar em ambiente controlado, verificar `curl -sSI http://127.0.0.1:8780/` e presença de `Content-Security-Policy` antes de considerar a implantação local aplicada.

## Riscos residuais e recomendações prioritárias

1. **Crítico para produção multiempresa:** não há PostgreSQL, `tenant_id`, papel administrador, isolamento de organização, migrações versionadas nem rollback. Implementar e testar antes de uso multiempresa.
2. **Alto:** recuperação de senha autônoma e verificação de e-mail não existem; não foram inventadas sem canal confiável de entrega. O gerente já consegue redefinir senha de vendedor; esse processo precisa de verificação de identidade fora da aplicação.
3. **Alto:** se o servidor for iniciado diretamente por `uvicorn` sem `load_mfa_key` e sem `GF_SECURITY_MFA_KEY`, MFA não estará ativo. Exigir chave no serviço de produção e falhar fechado; documentar unidade systemd/proxy quando houver implantação definida.
4. **Alto:** os backups do banco com dados pessoais não são cifrados pela aplicação nem possuem retenção/restauração automática testada. Usar volume e backup criptografados, cópia separada, teste periódico de restauração e política LGPD.
5. **Médio:** rate limiter é por processo e IP; proteção distribuída, firewall, monitoramento de CPU/disco/certificado/custo e alertas exigem infraestrutura. Sem proxy confiável, não aceitar `X-Forwarded-For` como identidade.
6. **Médio:** CSP permite estilo inline por compatibilidade; XSS deve continuar sendo evitado no código React. Não há sanitizador HTML geral; se HTML rico for introduzido, adicionar uma biblioteca mantida e testes.
7. **Médio:** não há fluxo geral de upload protegido, nem `Content-Type` e validação Pydantic estrita para cada ação do dispatcher `/api/action`. Limites de payload e autorizações existem; expandir schemas por operação e testes de IDs, datas, filtros e arquivos. Nenhum upload arbitrário deve ser habilitado sem revisão.
8. **Médio:** automação de voz/IA e integrações têm riscos de prompt injection, custo e ferramentas. Preservar aprovação humana e allowlist existentes; revisar cada ferramenta e eventos externos antes de produção. A autorização nunca deve depender do texto da IA.
9. **Médio:** WebAuthn, rotação de chave MFA, sessão por dispositivo com identificador forte e detecção distribuída de credential stuffing não foram implementados. A auditoria local gira em quatro arquivos; definir retenção, transporte seguro e alertas operacionais na implantação.
10. **Pendente:** `pip-audit`, `bandit`, `ruff`, `mypy` e `semgrep` não estavam instalados; não foram baixados. `npm audit --offline` usou apenas cache local e não prova ausência de avisos novos. Revisar versões em ambiente autorizado, sem atualizar dependências cegamente.

Esta auditoria fornece evidência para controles implementados, não uma declaração absoluta de segurança ou conformidade LGPD.
