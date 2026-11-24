# Grupo França Comercial — Linux local

Use esta cópia do projeto no Kali Linux. A interface é servida localmente em `http://127.0.0.1:8780`.

## Iniciar

Antes de iniciar, deixe `GF_SDR_DATA_DIR` apontando para o diretório de dados já existente, que contém `sdr.sqlite3`, e carregue as configurações locais seguras necessárias no ambiente. Não inicie com um caminho de dados novo ou vazio.

```bash
cd "/home/igor/Projetos/Geral/GrupoFrancaSDR/GrupoFranca_Plataforma/frontend"
npm run build
cd ..
python iniciar.py
```

`iniciar.py` liga a API FastAPI e a interface na porta local `8780`. Para parar, use `Ctrl+C` no terminal do servidor. O projeto não lê `.env.voice.example` automaticamente.

No Linux, `configuracao_local.py` não consegue abrir o arquivo DPAPI do Windows. Não cole credenciais em arquivos do frontend nem no navegador; configure-as no ambiente local já utilizado pelo administrador.

## Voz no navegador (Luiza, GPT-Live — texto abaixo parcialmente histórico; veja README.md)

Entre com uma conta já autorizada, abra **Histórico → Ligações individuais → Testar voz no navegador**, conceda a permissão de microfone e use **Iniciar teste de voz**. A sessão usa o microfone e a saída padrão do navegador e encerra ao receber uma recusa inequívoca, ao pedir para parar ou ao clicar em **Encerrar teste de voz**.

O teste conversa com o serviço Realtime configurado e pode consumir créditos da OpenAI. Não inicia telefonia, não usa Twilio e não envia mensagens. Para verificar somente captura e reprodução locais sem criar sessão com o provedor, use os testes automatizados do frontend.

Se o navegador bloquear o microfone, confirme a permissão do site `http://127.0.0.1:8780` nas configurações do Chromium/Firefox e feche outros aplicativos que possam estar usando o dispositivo.

Consulte [GUIA_TESTE_VOZ_NAVEGADOR.md](GUIA_TESTE_VOZ_NAVEGADOR.md) para detalhes de validação e [LIMPEZA_PROJETO.md](LIMPEZA_PROJETO.md) para o inventário deste trabalho.
