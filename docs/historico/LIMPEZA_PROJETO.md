# Limpeza e validação local

Data: 18/11/2026. Escopo exclusivo: `/home/igor/Projetos/Geral/GrupoFrancaSDR/GrupoFranca_Plataforma`.

## Inventário e decisões

| Item | Estado e decisão |
|---|---|
| `backend/`, `frontend/src/`, `frontend/public/`, testes e migrações | Mantidos. São código ativo e/ou validação do produto. |
| `frontend/dist/` | Reconstruído no Linux. O FastAPI serve o novo `dist/index.html` e `/assets`; o build anterior foi preservado no backup datado. |
| Bundle JavaScript atual em `frontend/dist/assets/` | O bundle anterior continha `new AudioContext({sampleRate:24e3})` enquanto o microfone Linux foi medido a 48 kHz. O bundle novo não contém essa criação forçada; ele inclui o tratamento de erros e o estado da chave OpenAI no navegador. |
| `frontend/public/voice-capture.js` | Mantido como fonte única do AudioWorklet. O FastAPI agora serve diretamente esse arquivo em `/voice-capture.js`, com cache desativado, em vez de usar uma cópia potencialmente velha do `dist`. |
| `frontend/node_modules/` | Os pares Rollup 4.68.4 e esbuild 0.28.2 para Linux foram extraídos exclusivamente do cache npm local, após backup dos pacotes antigos. Isso permitiu build e testes. O lockfile continua nas versões anteriores (4.66.0 e 0.25.12); uma reinstalação futura deve obter os binários Linux correspondentes ao lockfile. |
| `whatsapp_bridge/node_modules/` | Mantido. É dependência do bridge local, separada das dependências do frontend; não é duplicidade descartável. Nenhuma conexão ou mensagem foi iniciada. |
| `.venv/` | Mantido. É um ambiente Python de formato Windows (`Scripts/` e `Lib/`), não utilizável como venv Linux. Não foi apagado nem reconstruído. |
| `backup_atualizacoes/` | Mantido integralmente. Contém versões e entregas históricas; não há comprovação para descartar esses backups. |
| Scripts `.bat` e `.ps1` | Mantidos para fluxos Windows e por referências na documentação. Não são o procedimento Linux; o iniciador local é `python iniciar.py`. |
| `diagnostics/audio_probe.html` | Novo teste local e isolado do microfone real, AudioContext, analisador, AudioWorklet, RMS e limpeza. Não salva áudio nem acessa provedor. |
| Perfis temporários do Chromium | Os perfis gerados pelo diagnóstico foram arquivados em `backup_local/voz_linux_20261118_171014/`; a cópia do primeiro perfil foi feita antes de movê-lo. Não são código da aplicação. |
| `__pycache__` fora de `.venv` | Quatro diretórios de bytecode gerado, com arquivos de Python 3.13/3.15, copiados para o backup datado. As cópias originais foram mantidas porque a movimentação atômica foi recusada pelo filesystem (`PermissionError`). |
| Banco e credenciais | Nenhum arquivo de banco ou `.env` real foi encontrado dentro da raiz inventariada. O exemplo `.env.voice.example` foi mantido. Nenhum banco, chave ou credencial foi editado. |

## Movimentações e remoções

Os pacotes anteriores `frontend/node_modules/rollup` e `frontend/node_modules/esbuild` foram copiados e movidos para `backup_local/voz_linux_20261118_171014/offline_rollup_before/` antes da extração dos pares Linux. Os quatro arquivos `.tgz` usados estão na mesma pasta. Nenhum fonte, teste, dado, script, documentação ou backup histórico foi removido. O perfil descartável criado pelo primeiro diagnóstico Chromium foi movido de `diagnostics/chromium_probe/` para `backup_local/voz_linux_20261118_171014/archived_chromium_probe_profile/`, depois de copiado para `chromium_probe_profile_copy/`. O perfil da segunda execução está em `backup_local/voz_linux_20261118_171014/chromium_cdp_profile/`. Para restaurar o perfil movido, copie `archived_chromium_probe_profile/` de volta para `diagnostics/chromium_probe/`. A tentativa de arquivar os `__pycache__` originais não foi concluída por restrição de rename do filesystem; os originais permaneceram intactos e as cópias foram preservadas no arquivo abaixo.

A busca não encontrou arquivos `*.sqlite`, `*.sqlite3`, `*.db`, `*.log` ou `.env` reais dentro da raiz do projeto. Os dados externos à raiz não foram inspecionados nem alterados.

## Backup e restauração

Antes das mudanças deste trabalho, foi criado o backup local:

`backup_local/voz_linux_20261118_171014/`

Ele contém os fontes anteriores, `frontend/dist` anterior e um snapshot com a mesma estrutura de pastas em `snapshot/`. Cópias dos caches Python estão em `archived_pycache/snapshot/`.

Para restaurar os arquivos de código e o build anteriores, no diretório raiz do projeto:

```bash
cp -a backup_local/voz_linux_20261118_171014/snapshot/. .
```

Os caches originais ainda estão nos seus diretórios. Caso seja necessário restaurar a cópia arquivada de cache, use:

```bash
cp -a backup_local/voz_linux_20261118_171014/archived_pycache/snapshot/. .
```

## Linux: testes e execução

Os scripts npm foram ajustados para invocar os CLIs com `node`, sem depender de wrappers `.bin` com permissões Windows. Na pasta `frontend`, os comandos são `npm test -- --run src/BrowserVoiceTest.test.tsx` e `npm run build`. A mensagem de erro de `iniciar.py` também aponta para `npm run build`, não para um `.bat`.

Nesta execução, a checagem TypeScript, 25 testes direcionados do backend e todos os 56 testes do frontend passaram (incluindo 18 testes da captura e reprodução de voz). `npm run build` passou com 1.606 módulos transformados e gerou `dist/assets/index-DoOakr9D.js`. Os pacotes Linux foram recuperados do cache local sem rede; `package.json` e `package-lock.json` não foram alterados. `PYTHONDONTWRITEBYTECODE=1 python3 -c 'import backend.main; import backend.voice.browser'` passou. O servidor local em `127.0.0.1:8780` respondeu 200 para `/`, para o novo asset e para `/voice-capture.js`; este último era idêntico ao fonte e servido com `no-store`.

Diagnóstico Linux: PipeWire/PulseAudio ativo, fonte padrão `alsa_input.pci-0000_00_1f.3.analog-stereo`, estéreo 48 kHz, sem mute. Uma captura de 48.000 amostras em memória via `pw-record` mediu RMS 0,117717; nenhum áudio foi salvo. O Chromium local capturou o microfone físico pelo teste `diagnostics/audio_probe.html` duas vezes (a segunda após recarga): track mono 48 kHz, `AudioContext` em estado `running` e 48 kHz, `source.context === analyser.context === capture.context === mute.context`, RMS máximo 0,302494 e 0,399952, 23 chunks PCM em cada sessão, track `ended` e contexto `closed` ao terminar. A reprodução e o diálogo completos na interface principal ainda não foram verificados porque uma sessão de provedor poderia consumir créditos.

O iniciador Linux é `python iniciar.py` a partir da raiz; ele liga em `127.0.0.1:8780`. Em Kali, `configuracao_local.py` não carrega o arquivo DPAPI do Windows. O ciclo de inicialização padrão também abre/cria o banco, atualiza estados pendentes de email/WhatsApp e inicia workers. Como não há banco dentro da raiz e a solicitação restringe este trabalho a ela, o ciclo de vida padrão não foi iniciado para evitar criar ou alterar dados fora do escopo. O servidor foi validado com `uvicorn backend.main:app --host 127.0.0.1 --port 8780 --lifespan off`; isso verifica HTTP/rotas sem inicializar banco ou workers. Para uso completo, `GF_SDR_DATA_DIR` e as configurações locais precisam apontar para dados existentes e autorizados pelo operador.

### Ajuste de interrupção de voz em 19/11

Nenhum arquivo foi removido ou movido. Cópia local anterior à alteração: `backup_local/barge_in_20261119_012656/` (fontes Python e testes). A nova lógica usa a transcrição e o estado de reprodução para impedir que o VAD interrompa a própria fala da IA por eco. Foram alterados `backend/voice/browser.py`, `frontend/src/browserVoice.ts`, `frontend/src/BrowserVoiceTest.tsx`, `frontend/src/BrowserVoiceTest.test.tsx`, `backend/tests/test_browser_voice.py` e o teste legado `backend/tests/test_voice.py`, que ainda tentava simular um worker removido do módulo principal. Passaram 102 testes de backend e 57 de frontend. O build TypeScript/Vite gerou `frontend/dist/assets/index-zFk4R2-f.js`. O processo local foi reiniciado em `127.0.0.1:8780` com as variáveis já presentes no processo anterior; o valor da chave não foi mostrado. Para restaurar os fontes Python anteriores, copie cada arquivo da estrutura `backup_local/barge_in_20261119_012656/backend/` para o mesmo caminho na raiz. O frontend anterior ao ajuste continua no histórico de backups locais de voz; não há exclusão a restaurar.

## Organização sem exclusões em 19/11/2026

Inventário: 21.139 arquivos e 2.392 diretórios, incluindo dependências, backups e arquivos gerados. As 16 peças de documentação de versões antigas não são usadas pelo código ativo e não têm referências nos guias atuais. Foram movidas da raiz para `arquivo_local/historico_versoes/`: os seis `CODIGOS_*.md`, cinco `ENTREGA_*.md`, `GUIA_VERSAO_1_2.md`, `GUIA_VERSAO_1_3.md`, `INTEGRACAO_WHATSAPP_1_4.md`, `PLANO_SDR_VOZ.md` e `PROGRESSO_SDR_VOZ.md`. Elas continuam disponíveis para consulta; não foram apagadas.

Antes da movimentação, foi criado `backup_local/organizacao_20261119_015925/itens_originais.tar.gz` (34.442.938 bytes), com os caminhos originais e manifesto SHA-256 em `MANIFESTO.json`. O ambiente virtual de Windows `.venv/` foi movido para `arquivo_local/legado_windows/venv_windows/`, após confirmar que não contém `bin/python` para Linux. A primeira tentativa de mover `.venv/` foi recusada porque a pasta estava sem permissão de escrita; sua permissão original foi restaurada após o movimento. `.pytest_cache/` e os quatro `__pycache__/` permaneceram onde estavam: são caches gerados, pequenos e podem reaparecer nos próximos testes. O manifesto registra separadamente os itens efetivamente movidos e os mantidos.

Foram mantidos sem alteração: código e testes em `backend/` e `frontend/src/`, `frontend/public/voice-capture.js`, build servido em `frontend/dist/`, os dois `node_modules/` de componentes diferentes, `iniciar.py`, configurações, exemplos de ambiente, migrações, diagnósticos, scripts Windows referenciados pela documentação, guias atuais, `backup_local/` e `backup_atualizacoes/`. Nenhum banco, credencial ou arquivo `.env` foi movido. Nenhum arquivo foi removido definitivamente.

Para restaurar um documento movido, a partir da raiz do projeto, por exemplo:

```bash
mv arquivo_local/historico_versoes/GUIA_VERSAO_1_3.md ./GUIA_VERSAO_1_3.md
```

O mapa completo está em `backup_local/organizacao_20261119_015925/MANIFESTO.json`. A cópia de segurança também pode ser extraída localmente com `tar -xzf backup_local/organizacao_20261119_015925/itens_originais.tar.gz -C .`, se for preciso restaurar os caminhos originais. Antes de extrair tudo, confira o manifesto para evitar substituir arquivos posteriores.

Para recolocar o ambiente virtual de Windows na raiz, se um dia for necessário: `chmod u+w arquivo_local/legado_windows/venv_windows && mv arquivo_local/legado_windows/venv_windows .venv && chmod 505 .venv`. Esse ambiente não executa Python no Kali; o servidor local usa `python3 iniciar.py`.

### Atualizadores Windows na pasta pai

Os seis arquivos `ATUALIZAR_*.ps1` mostrados no editor estavam em `/home/igor/Projetos/Geral/GrupoFrancaSDR/`, ao lado de `GrupoFranca_Plataforma/`, e não dentro dela. Eram atualizadores PowerShell de versões antigas, sem referências no código ativo do Kali. Em 19/11, foram copiados para `../backup_organizacao_20261119_020713/atualizadores_originais.tar.gz` e movidos para `../arquivo_local/atualizadores_windows/`. O manifesto com nomes, destinos e SHA-256 está em `../backup_organizacao_20261119_020713/MANIFESTO.json`. Nenhum desses scripts foi apagado. A permissão da pasta pai foi restaurada ao modo original `505` após a operação; o projeto e o backup `BACKUP_ANTES_SDR_20261105_230935/` não foram alterados.

Para restaurar um atualizador específico, libere temporariamente a escrita na pasta pai, mova o arquivo arquivado para ela e restaure a permissão: `chmod u+w .. && mv ../arquivo_local/atualizadores_windows/ATUALIZAR_AGENDA_1_6.ps1 .. && chmod 505 ..`. Use o nome correspondente no manifesto para os demais. A cópia no `.tar.gz` permanece disponível se necessário.
