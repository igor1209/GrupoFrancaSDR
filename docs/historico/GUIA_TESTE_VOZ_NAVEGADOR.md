# Conversar com a Luiza (guia atual, 20/11/2026)
O teste antigo "Testar voz no navegador" foi removido: existe uma única opção, **Histórico → Ligações individuais → Conversar com a Luiza**.
Reinicie o servidor após atualizar, recarregue com Ctrl+Shift+R, use fones, diga "alô". Variáveis: `GF_LIVE_MODEL`, `GF_LIVE_VOICE`.
Logs: `diagnostics/voice_events.log` (linhas `live session` e `live event`, com `cid`; sem falas).
As seções abaixo sobre a chave local (`read -s`, `verificar_config_voz.py`) continuam válidas; o que descreve buffer de 350 ms, instruções do modo Realtime e a captura por AudioWorklet é HISTÓRICO e não se aplica mais.

---
# Grupo França — teste de voz no navegador no Linux

Atualizado em 18/11/2026 para `/home/igor/Projetos/Geral/GrupoFrancaSDR/GrupoFranca_Plataforma`.
A interface final só deve ser iniciada depois de compilar o frontend Linux com `npm run build`.

## Reprodução, duração e conversa

O áudio recebido usa um buffer inicial de 350 ms. Os trechos são agendados no mesmo `AudioContext` em tempos consecutivos, antes de o anterior terminar; a fila não espera o callback `onended` para iniciar o próximo. O navegador converte cada `AudioBuffer` de PCM 24 kHz para a taxa nativa do contexto. A interrupção por voz agora é opcional e começa desativada para evitar que eco, respiração ou ruído cortem a resposta. Quando o operador a habilita, o backend confirma a detecção após 300 ms. O cancelamento automático do provedor está desativado no modo navegador. O limite de fila continua em 45 segundos. A sessão não tem timeout; termina por pedido de parada, clique em Encerrar, fechamento da página ou falha de conexão.

Para diagnosticar pausas, abra o console do navegador e filtre `[teste de voz][áudio]`. Cada chunk registra hora de chegada, tamanho, intervalo desde o anterior, horário de reprodução agendado, fila, estado e taxa do `AudioContext`; o encerramento ou interrupção registra o motivo. O terminal do backend registra `speech_started`, `speech_stopped`, `audio.delta`, `audio.done` e `response.done` com horários, tamanhos e intervalos sem transcrição nem credenciais. Se o log mostrar `fila sem áudio disponível`, compare o intervalo com os `audio.delta` do servidor. Após atualizar `backend/voice/browser.py`, reinicie o servidor no mesmo terminal que contém a chave.

O modo de navegador fixa as instruções de saída em português do Brasil e reforça ritmo conversacional,
frases curtas e variadas. Mantém a configuração de voz existente — cujo padrão é `marin` — e rejeita um
identificador fora da lista suportada pelo modelo Realtime configurado; instruções não eliminam por completo
características sintéticas da voz. Respostas
indiretas e dúvidas são tratadas pelo significado e contexto. Por exemplo, "me explica melhor como funciona"
continua a conversa. Somente um pedido explícito para parar/encerrar termina a sessão; recusa comercial e respostas ambíguas continuam o diálogo.

## Iniciar e testar no Kali Linux

### Chave local e estados separados

`configuracao_local.py` só carrega configuração protegida por DPAPI no Windows. No Kali, `.env.voice.example` é referência e não é lido automaticamente. A sessão do navegador lê `GF_VOICE_OPENAI_API_KEY` do ambiente do processo, além de modelo/voz opcionais. Twilio, número de origem e URL pública são requisitos da telefonia, que continua desativada.

Para conferir somente presença ou ausência, sem imprimir valores, execute na raiz:

```bash
python3 verificar_config_voz.py
```

Para ver imediatamente o estado do terminal atual, use `python3 verificar_config_voz.py --current`. Para fornecer a chave, primeiro entre no Bash com `bash` e espere o prompt reaparecer. Execute **uma linha por vez**; não cole o bloco inteiro no terminal:

```bash
read -r -s -p 'Chave OpenAI (digitação oculta; pressione Enter): ' GF_VOICE_OPENAI_API_KEY
printf '\n'
export GF_VOICE_OPENAI_API_KEY
python3 verificar_config_voz.py --current
```

Durante `read -s`, nada digitado aparece; isso é intencional. Digite a chave no terminal e pressione Enter antes da próxima linha. O verificador deve mostrar apenas `GF_VOICE_OPENAI_API_KEY: configurada`. Se ficar preso, pressione Ctrl+C e recomece linha por linha. Depois, com build pronto e diretório de dados existente configurado em `GF_SDR_DATA_DIR`, execute `python3 iniciar.py` no mesmo Bash. Não inicie uma segunda instância na porta 8780. O teste real do navegador pode consumir créditos da OpenAI.

1. Confirme que `GF_SDR_DATA_DIR` aponta para o diretório de dados existente e que as configurações necessárias foram disponibilizadas ao processo por meio do mecanismo local seguro. Não use um diretório vazio.
2. No terminal Bash, compile o frontend e inicie a aplicação:

   ```bash
   cd "/home/igor/Projetos/Geral/GrupoFrancaSDR/GrupoFranca_Plataforma/frontend"
   npm run build
   cd ..
   python iniciar.py
   ```

3. Abra `http://127.0.0.1:8780` no Chromium ou Firefox, entre com uma conta existente autorizada e vá a **Histórico → Ligações individuais → Testar voz no navegador**.
4. Clique em **Iniciar teste de voz** e autorize o microfone do site. Faça perguntas em pt-BR; dúvidas, explicações incompletas, recusa comercial e frases negadas não encerram a sessão. Peça explicitamente para parar ou use o botão Encerrar.
5. Clique em **Encerrar teste de voz** ao concluir e confirme que o indicador do microfone desaparece. A próxima sessão deve iniciar com um novo `AudioContext` fechado/limpo e nova captura de microfone.

O serviço mantém a sessão no navegador e não inicia telefonia, Twilio, WhatsApp, agenda ou alterações de contatos. Uma sessão real com o modelo Realtime pode consumir créditos OpenAI; não a inicie durante validação automatizada.

No Kali, `configuracao_local.py` não carrega DPAPI. O `.env.voice.example` é somente documentação e não é lido automaticamente. Não cole chaves em arquivos frontend nem as exiba no terminal.

Se a permissão falhar, verifique as permissões do site para `http://127.0.0.1:8780`, o estado do microfone em Chromium/Firefox e se outro aplicativo já ocupa o dispositivo. A validação automatizada deste trabalho usa microfone sintético do Chromium, sem acessar a OpenAI.

Se a tela mostrar `invalid_api_key`, a captura local avançou até a autenticação do provedor, que recusou a chave. Pare o servidor, confira se a variável contém uma chave da **API OpenAI** válida (não uma credencial da assinatura ChatGPT), substitua-a no mesmo terminal sem exibir seu valor e reinicie `python3 iniciar.py`. O verificador `verificar_config_voz.py` confirma presença, não validade junto ao provedor.

A compilação Vite foi concluída localmente com pares Rollup/esbuild Linux recuperados do cache npm, sem rede. `package-lock.json` conserva as versões originais; uma reinstalação futura precisa obter os binários Linux correspondentes ao lockfile. Consulte `LIMPEZA_PROJETO.md` para os resultados e o backup.

## O que foi implementado

- Microfone e alto-falante pelo navegador, com Iniciar, Encerrar, estado e contador. Áudio PCM mono a 24 kHz passa pelo servidor autenticado até a OpenAI; a chave permanente permanece no servidor. A configuração segue o [contrato oficial de conversação Realtime](https://developers.openai.com/api/docs/guides/realtime-conversations).
- Uma sessão simultânea no processo local da instalação, revalidação de autenticação e permissão, encerramento por solicitação, desconexão ou falha, e liberação dos recursos de áudio. Use um único processo local para que a trava de sessão continue efetiva.
- Uso da versão aprovada de abertura/base e do modelo/voz configurados. Evidências e qualificação reutilizam os schemas e o classificador determinístico existentes, em memória. Não há leitura de contatos reais para conversar nem gravação de transcrições ou resultados no banco.
- Ferramentas com efeitos reais são simuladas, sem executor comercial. Agenda e retorno continuam indisponíveis; pedidos não criam eventos, mensagens, bloqueios reais, retornos ou atividades. O modo não valida o teste telefônico nem libera campanhas.
- Bloqueio de ativação telefônica na API e dos controles correspondentes na interface. O worker telefônico não inicia consultas a provedores nem discagem nesta entrega. A infraestrutura anterior foi preservada para uma futura etapa explicitamente aprovada.
- Os testes offline usam somente provedores simulados e dados temporários; nenhuma conexão externa é iniciada.

Não foram feitas compras, mudanças de cobrança ou ativação de recarga automática. O saldo e a política de cobrança da conta não foram consultados nem alterados. Cada teste iniciado pelo operador usa a chave já configurada e pode consumir os créditos disponíveis; erro do provedor encerra a sessão sem repetição automática.

## Validação e limites

Os resultados executados nesta cópia estão em `LIMPEZA_PROJETO.md`. Os testes de navegador usam microfone sintético do Chromium; não houve sessão real com provedor.

**Não foi validado com microfone físico nem com sessão real do provedor:** o teste do Chromium usou dispositivo de áudio sintético e não acessou OpenAI. Uma sessão real pode consumir créditos; nenhum teste pago foi iniciado.

## Recuperação

O backup local datado `backup_local/voz_linux_20261118_171014/snapshot/` preserva os arquivos anteriores a esta correção. Consulte `LIMPEZA_PROJETO.md` para os comandos de restauração.
