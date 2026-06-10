# Setup Discord Bot

## Passo 1: Criar Bot no Discord Developer Portal

1. Acesse: https://discord.com/developers/applications
2. Clique em **"New Application"** e dê um nome (ex: "Mu Domix Monitor")
3. Vá para a aba **"Bot"** (esquerda)
4. Clique em **"Add Bot"**

## Passo 2: Obter o Token

1. Na aba **Bot**, clique em **"Reset Token"** ou **"Copy"** se já estiver criado
2. Copie o token que aparece
3. Cole no arquivo `.env`:
   ```
   DISCORD_BOT_TOKEN=seu_token_aqui
   ```

## Passo 3: Configurar Permissões

1. Na aba **Bot**, procure por **"TOKEN PERMISSIONS"**
2. Selecione as permissões:
   - `applications.commands` (para slash commands)
   - `bot` (acesso geral)
3. Copie a URL gerada em **SCOPES** e abra no navegador para adicionar o bot ao seu servidor

## Passo 4: (Opcional) Configurar Guild ID

Se quiser que o comando `/tracking` apareça apenas em um servidor específico:

1. No Discord, ative **"Developer Mode"** (User Settings > Advanced)
2. Clique com botão direito no servidor e **"Copy Server ID"**
3. Cole no arquivo `.env`:
   ```
   DISCORD_GUILD_ID=seu_guild_id_aqui
   ```

## Passo 5: Criar arquivo `.env`

Crie um arquivo chamado `.env` na mesma pasta do `market_monitor_v3.py`:

```
DISCORD_BOT_TOKEN=seu_token_do_bot_aqui
DISCORD_GUILD_ID=seu_guild_id_aqui
```

## Passo 6: Rodar o Bot

```bash
.venv\Scripts\python.exe .\market_monitor_v3.py --bot
```

Ou com Guild ID específico:

```bash
.venv\Scripts\python.exe .\market_monitor_v3.py --bot --guild seu_guild_id
```

## Comandos Disponíveis

No Discord, em qualquer canal:

- `/tracking` — mostra estado e query atual
- `/tracking on` — ativa o monitor
- `/tracking off` — desativa o monitor
- `/tracking bronze armor zen` — ativa tracking para "bronze armor zen"

## Troubleshooting

**Bot não aparece online?**
- Verifique se o token está correto
- Certifique-se de que o bot foi adicionado ao servidor

**Comando `/tracking` não aparece?**
- Espere alguns segundos após o bot iniciar
- Se tem GUILD_ID configurado, só aparecerá nesse servidor
- Sem GUILD_ID, os comandos são globais (pode levar até 1 hora)

**Token inválido?**
- Gere um novo token no Developer Portal
- Copie e cole corretamente no `.env`
