# Continuar em outro computador

Guia para levar o Filtrampo a outro Windows e seguir de onde paramos. Escrito em 30/12/2026.

O código, a documentação e o histórico estão no GitHub. As vagas, o cadastro, o currículo e as respostas estão no Supabase. **Só a pasta privada precisa ser levada à mão**, porque guarda senhas e este repositório é público.

## 1. No computador antigo

1. Pare a busca: `Ctrl+C` na janela dela, ou feche a janela.
2. Copie para um pendrive a pasta `vagas-qa-privado`, que fica em `%USERPROFILE%`. Não mande por e-mail, mensagem ou GitHub: ela tem senhas.

| Na pasta privada | Levar? |
|---|---|
| `config.json`, `perfil.json`, `curriculo.json` | Sim, sem eles a busca não roda |
| `chave-anthropic.txt` | Sim, para a nota do currículo com IA |
| `muse.json` | Sim, liga o Muse |
| `ia.json` | Se existir: liga o currículo por vaga com IA e guarda o teto de gasto |
| `retornos.json`, `gastos-ia.json` | Se existirem: e-mails já lidos e gasto do mês |
| `aprendizado.json`, `prospectadas.json` | Sim, se existirem |
| `curriculos/`, `candidaturas/`, `avaliacoes/`, `avaliacao.json`, `curriculo-*.json` | Opcional: é o histórico |
| `navegador/` | Não. São as entradas nos sites, presas ao computador antigo; você entra de novo quando precisar |

Prefere não copiar senhas? Leve só `perfil.json`, `curriculo.json` e `muse.json` e siga "Sem copiar as senhas", no fim.

## 2. No computador novo

Instale o [Python](https://www.python.org/downloads/) 3.11 ou mais novo (marque **Add python.exe to PATH**), o [Git](https://git-scm.com/downloads) e, se não houver, o Edge ou o Chrome. Depois, no PowerShell:

```powershell
cd $env:USERPROFILE
git clone https://github.com/SEU-USUARIO/filtrampo.git
python -m pip install playwright
```

Troque `SEU-USUARIO` pelo seu usuário do GitHub. Não precisa rodar `playwright install`: o bot usa o Edge ou o Chrome já instalado.

Copie `vagas-qa-privado` do pendrive para `%USERPROFILE%`, ao lado de `filtrampo`:

```
%USERPROFILE%\
  filtrampo\
  vagas-qa-privado\
```

Lado a lado, o bot acha a pasta sozinho. Em outro lugar, crie a variável de ambiente `VAGAS_PRIVADO` com o caminho. Evite a pasta Documentos: o Windows pode impedir o Git e o Python de gravar nela.

## 3. Conferir

```powershell
cd $env:USERPROFILE\filtrampo
python -m unittest discover -s tests -t .
python -m robo candidatar
```

O primeiro comando tem de terminar em `OK` (leva cerca de um minuto). O segundo entra no banco e lista as vagas aprovadas, sem abrir nem enviar nada: se listou ou disse que não há vagas, a ligação está certa.

Para poder publicar mudanças, configure uma vez o Git com o mesmo nome e e-mail dos commits anteriores. O primeiro `git push` abre a entrada no GitHub.

## 4. Ligar a busca

Abra `iniciar.bat` ou rode `python -m robo vigiar`. A primeira rodada leva uns 8 minutos. A busca só funciona com a janela aberta e o computador acordado.

**Só um computador por vez.** Dois `vigiar` ligados disputam os mesmos pedidos, e o que começa marca como "parou" a candidatura aberta no outro.

O app no celular não muda.

## 5. Abrir com uma IA

Abra a pasta `filtrampo` no Claude Code e cole:

> Leia o AGENTS.md, o CLAUDE.md, o ROTEIRO.md, o ARQUITETURA.md e o OUTRO-COMPUTADOR.md. Estamos continuando o projeto neste computador. Confira se tudo está instalado, rode os testes e me diga o próximo passo.

A conversa antiga não vai junto. O que ela decidiu está nesses arquivos; o jeito de trabalhar do dono está aqui:

- Faça tudo o que não envolva senha. Pergunte só quando não houver como seguir.
- Responda em português simples, sem jargão.
- Vaga de qualquer empresa serve, menos as bloqueadas. Fonte nova entra no código, sem pedir cadastro manual.
- Tudo local e para uma pessoa só. Cadastro público fechado e nada contratado por enquanto.
- Abriu aba no navegador dele? Feche ao terminar.
- Outra IA (o Muse) também manda commits para a `main`: `git pull` antes de mexer.

O Muse precisa enxergar, no computador novo, a pasta `vagas-qa-privado\candidaturas`, onde o bot deixa o pacote de cada vaga.

## 6. Onde paramos

- Busca, app, nota do currículo, métricas e bot prontos. Todos os arquivos de `supabase/` que o app usa já rodaram no banco, inclusive `metricas.sql` e `muse.sql`.
- Greenhouse, Lever, Ashby e InHire ficam com o bot; os outros sites, com o Muse. Quem envia é sempre a pessoa.
- **Nenhuma candidatura real foi até o fim ainda.** É o próximo passo, e é o que confirma os rótulos e o envio em cada site.
- O InHire faz uma verificação de segurança ao anexar o currículo e pode recusar a janela do bot.

Falta, do lado do dono:

1. A primeira candidatura real em cada site.
2. Aceitar a política nova no app.
3. Completar **Perfil > Respostas prontas** e responder às perguntas da **Nota do currículo**.
4. O piloto de cinco candidaturas com o Muse (`ROTEIRO.md`, item 10).

## Sem copiar as senhas

Use `modelos-privados/config.json` como base do `config.json` na pasta privada nova e rode, digitando você mesmo cada senha:

```powershell
python -m robo banco
python -m robo email
python -m robo chave-ia
```

São o login do app, a senha de app do Gmail e a chave da API da Anthropic. As regras de busca vêm do cadastro no banco.

## Depois de conferir

No computador antigo, deixe a busca desligada. Se ele não for seu ou for devolvido, apague dele a pasta `vagas-qa-privado` e troque a senha de app do Gmail e a chave da API. Só faça isso depois que o novo estiver funcionando.
