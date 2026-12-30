# Filtrampo

Busca vagas em 18 áreas, aplica regras eliminatórias, dá uma nota com justificativa e mostra tudo em um app de celular para aprovação.

```
robô (seu computador) ──> Supabase (banco com login) <── app (GitHub Pages)
        │
        └── lê vagas-qa-privado/ (perfil, pisos, bloqueio, senhas), que fica FORA do repositório
```

O repositório é público, então nenhum dado pessoal pode entrar aqui.

Aonde o projeto quer chegar, o que já funciona e o que vem depois: [ROTEIRO.md](ROTEIRO.md). Como o código é organizado: [ARQUITETURA.md](ARQUITETURA.md). É uma IA? Comece por [AGENTS.md](AGENTS.md). Vai mudar de computador? [OUTRO-COMPUTADOR.md](OUTRO-COMPUTADOR.md).

## 1. Testar o robô (sem conta nenhuma)

Requer Python 3.11+. Deixe as duas pastas lado a lado:

```
alguma-pasta/
  filtrampo/           este repositório
  vagas-qa-privado/    config.json e perfil.json (modelos em modelos-privados/)
```

Dentro de `filtrampo` (no Mac e no Linux, use `python3`):

```
python -m unittest
python -m robo testar
```

`testar` busca e avalia vagas reais, mas não grava nada.

## 2. Banco (Supabase)

1. Crie um projeto em supabase.com.
2. No **SQL Editor**, rode, nesta ordem, `esquema.sql`, `cadastro.sql`, `excluir_conta.sql`, `aceites.sql`, `areas.sql`, `avaliacoes.sql`, `respostas.sql`, `candidaturas.sql`, `muse.sql`, `metricas.sql` e `resumo.sql`, da pasta `supabase`. Os arquivos `testar_*.sql` conferem a exclusão, o aceite, a avaliação, as respostas, os pedidos de candidatura e as datas das métricas com contas fictícias e desfazem tudo no fim.
3. Em **Authentication**, crie o seu usuário (e-mail e senha) e **desative novos cadastros**.
4. Nas chaves de API do projeto, copie a URL e a chave **pública** (publishable ou anon). Nunca use a chave secreta.
5. Preencha `docs/config.js` com a URL e a chave pública.
6. Rode `python -m robo banco` e digite o login criado. O comando testa a entrada e preenche o `config.json` privado.

Depois: `python -m robo rodar`.

### Cadastro

`python -m robo cadastro` leva uma única vez as regras de `config.json`, `perfil.json` e `curriculo.json` para o banco. A partir daí vale o cadastro do banco, que se muda na tela **Perfil** do app: área, nomes de vaga, nível, vagas só no Brasil ou também fora, modelo, cidade, contrato, piso, inglês, empresas bloqueadas e vagas afirmativas. Mudar o bloqueio só no `config.json` deixa de ter efeito.

A escolha de vagas afirmativas pode revelar um dado sensível. Ela fica em uma tabela separada, só com autorização, e apagar a resposta remove a linha.

## 3. App (GitHub Pages)

1. Crie um repositório público e envie **só** a pasta `filtrampo`, com `git push`. O envio pelo site do GitHub ignora o `.gitignore`.
2. Em **Settings > Pages**, escolha *Deploy from a branch*, branch `main`, pasta `/docs`.
3. Abra o endereço no celular e use "Adicionar à tela inicial".

Sem `docs/config.js` preenchido, o app abre com dados de exemplo.

## 4. Alertas por e-mail (LinkedIn e Gupy)

1. Crie alertas de vaga nos dois sites.
2. Ative a verificação em duas etapas no Google e gere uma **senha de app**.
3. Rode `python -m robo email` e cole a senha de app quando ele pedir. O comando testa a entrada e preenche o `config.json` privado.

Para manter a caixa limpa, crie no Gmail um filtro que mande os alertas para um marcador chamado `Vagas`. O robô lê a caixa de entrada e essa pasta.

O robô consulta apenas mensagens dos remetentes listados e não as marca como lidas. A senha de app, porém, dá acesso à caixa toda: guarde o arquivo com cuidado.

## 5. Deixar rodando

Abra `iniciar.bat` (Windows) ou `./iniciar.sh` (Mac/Linux). Busca a cada 2 horas enquanto a janela estiver aberta e o computador acordado.

## 6. Várias pessoas, no servidor (ainda não contratado)

`python -m robo servidor` faz uma rodada para todas as pessoas: busca nos sites uma vez e avalia para cada uma. Atende só quem tem cadastro, aceitou a política e não pausou o robô.

O robô usa um login próprio, que não lê nem altera nenhuma tabela. Ele só chama três funções de `supabase/robo_servidor.sql`: ler as regras de cada pessoa (sem e-mail e sem currículo), ler as vagas já gravadas e gravar a rodada, sem mexer no que a pessoa já decidiu. A chave secreta do Supabase não é usada. `supabase/testar_robo_servidor.sql` confere tudo isso e se desfaz no fim.

1. Rode `supabase/robo_servidor.sql` no SQL Editor.
2. Crie um usuário para o robô e autorize-o como diz o começo do arquivo.
3. No cofre do servidor, guarde `ROBO_URL`, `ROBO_CHAVE_PUBLICA`, `ROBO_EMAIL` e `ROBO_SENHA`.

O registro do servidor mostra só quantidades, sem dados de pessoas. Alertas por e-mail e PDFs de currículo não rodam no servidor.

Cada área é uma entrada em `docs/areas.js`, com nomes, contexto, buscas, fontes e habilidades próprias. Em "Outra área", valem os nomes que a pessoa escreveu. A pesquisa que levou às áreas e aos sites está em [AREAS.md](AREAS.md).

## Currículo por vaga

Com `curriculo.json` na pasta privada (modelo em `modelos-privados/`), cada vaga aprovada ganha um PDF em `vagas-qa-privado/curriculos/`, gerado na rodada seguinte ou com `python -m robo curriculos`. Precisa do Edge ou do Chrome instalado.

O que a vaga pede vem primeiro. O robô só reordena e omite trechos do original: um teste barra qualquer texto que não esteja lá, ou que mude de empresa.

## Nota e melhorias do currículo

No app, em **Perfil > Nota do currículo**, com o `vigiar` aberto no computador e a chave da IA configurada (abaixo). Pelos comandos:

```
python -m robo avaliar                  nota ATS nas 10 melhores vagas, de graça
python -m robo avaliar --vaga 1         o que falta para a primeira da lista
python -m robo avaliar --vaga 1 --ia    leitura humana e sugestões da IA (pago)
python -m robo aplicar --itens 1,3      gera um currículo novo com as sugestões aceitas
python -m robo aplicar --itens 1,3 --usar   e passa a usá-lo, guardando o anterior
```

A parte com IA usa a API da Anthropic, cobrada à parte do plano do Claude. Crie a chave no Console da Anthropic e rode `python -m robo chave-ia` (com `--senha-em arquivo.txt`, ele lê a chave do arquivo): ele testa a chave sem custo e a guarda na pasta privada. Nome e contatos não são enviados. `python -m robo comparar-ia` mede custo e qualidade dos modelos com currículos fictícios e para no teto de gasto (`--teto`, US$ 0,50 por padrão). Como a nota é feita e os números medidos estão no [ROTEIRO.md](ROTEIRO.md).

## Candidatura pelo bot

O bot abre a vaga em uma janela do Edge ou do Chrome, anexa o currículo, preenche o que sabe e para. Quem confere e envia é a pessoa. Precisa do Playwright, a única dependência externa: `python -m pip install playwright`.

Pelo app, toque em **Candidatar** na vaga, com o `vigiar` aberto no computador. Em até 10 segundos a janela abre lá, e a vaga mostra no celular em que ponto está: esperando, preenchendo, quantas respostas faltam, enviada ou por que parou. Vai uma vaga por vez; a próxima espera a janela fechar. Fechar o `vigiar` fecha a janela.

Pelos comandos:

```
python -m robo candidatar                    lista as vagas aprovadas no app
python -m robo candidatar --vaga 1           abre e preenche a primeira
python -m robo candidatar --link https://...  uma vaga que não está no app
```

- Preenche formulários do Greenhouse, do Lever, do Ashby e da InHire e tenta qualquer outro site em que houver um formulário de candidatura. Nos que não conhece, não percebe o envio: toque em "Já enviei". Vaga da Himalayas, do LinkedIn ou do Indeed abre no seu navegador de sempre: vá até o formulário da empresa, copie o endereço e cole na janela do bot, que continua dali.
- Sólides e Gupy pedem conta. Entre na sua na janela que abriu (fica guardada para as próximas) e avance pelas páginas: o bot completa os campos vazios de cada uma e não clica em nada. Na Sólides, **Quero me candidatar** pode enviar na hora. Na Gupy, depois de enviar, toque em **Já enviei** no app. As telas depois da entrada ainda não foram conferidas com uma conta real.
- Nome, e-mail e LinkedIn vêm do currículo. Telefone, cidade, pretensão e inglês vêm de **Perfil > Respostas prontas**, que já aproveita o cadastro e o currículo; sem outro valor ali, a pretensão é o salário mínimo do nível da vaga. Lá também aparecem as perguntas novas que o bot encontrar; o que a pessoa responder no site da vaga e enviar é guardado para as próximas. A resposta só é usada quando a pergunta é a mesma e, em lista, quando a opção é igual.
- Pergunta sobre raça, gênero, saúde ou documentos, e a que só vale para uma empresa, não é guardada: a pessoa responde no site.
- Pergunta sem resposta fica em branco e aparece no terminal. Aceite de termos nunca é marcado.
- Ao anexar o currículo, alguns sites já o recebem, antes do envio da candidatura.
- O que foi escrito em cada vaga fica em `candidaturas/`, na pasta privada. Quando o site confirma o envio, a vaga aprovada passa para "Enviada" no app.

Com o Muse ligado (`muse.json` na pasta privada, modelo em `modelos-privados/`), o bot fica com Greenhouse, Lever, Ashby e InHire. Nas outras vagas, ele separa os dados em `candidaturas/`, o app mostra "Esperando o Muse" e o Muse atende a fila: os textos para dar a ele estão no `MUSE.md`. O que ele não souber aparece no app, na própria vaga. As vagas que o Muse achar entram sozinhas por `prospectadas.json`, ou com `python -m robo importar`.

Para o Muse também enviar, ponha `"enviar": true` no `muse.json` e use o texto com envio do `MUSE.md`. Tocar em Candidatar passa a autorizar o envio daquela vaga, que só sai com tudo respondido. Candidatura enviada não tem volta.

Com `ia.json` na pasta privada (modelo em `modelos-privados/`), cada candidatura leva um currículo reescrito para a vaga, só com fatos seus. Usa a chave da API e para no teto mensal, em dólar; a partir de `avisar_em`, o app avisa quanto já foi gasto. O antes e o depois ficam em `adaptacao.json`, junto do PDF.

Com o e-mail configurado, a busca também lê as respostas das empresas em que você se candidatou e muda a etapa da vaga. Para desligar, ponha `"retornos": false` na parte `email` do `config.json`.

## De onde vêm as vagas

| Fonte | Como entra |
|---|---|
| Himalayas (vagas remotas de várias empresas) | API pública; em português, ou em qualquer língua se alguém quiser vagas de fora |
| Sólides Vagas (todas as áreas) | Conector oficial, sem login; remotas do país todo, híbridas e presenciais só na cidade de quem quer; anúncios de até 60 dias |
| Jobicy (vagas remotas) | API pública, no máximo uma leitura por hora |
| Comunidades brasileiras no GitHub (TI, dados e design) | API oficial, anúncios de até 60 dias |
| Sites de carreira em Lever, Greenhouse e Ashby | API pública |
| Páginas de vagas na InHire (empresas brasileiras) | Lista pública de cada empresa; candidatura sem conta |
| LinkedIn | Alerta por e-mail |

Vaga encerrada na Himalayas, na Sólides, na Jobicy ou no GitHub sai do app na busca seguinte.

Os sites que ainda não entraram na busca estão em [AREAS.md](AREAS.md).

## Mais empresas

O robô já consulta as empresas de `robo/empresas.py`; o bloqueio do `config.json` vale para todas. Para incluir outras, acrescente em `portais` empresas cujo site de carreira use Lever, Greenhouse ou Ashby. O código aparece no endereço: em `jobs.lever.co/ciandt`, é `ciandt`.

## Regras de avaliação

Descarta: empresa bloqueada, vaga só para quem mora em outro país, vaga de fora que aceita o Brasil (se a pessoa quer só as daqui), vaga repetida, salário informado abaixo do piso e o que não combina com o cadastro (nível, modelo, cidade, contrato, inglês e vaga afirmativa de grupo que a pessoa não marcou, que o app nem mostra). Sem cadastro, vale: Pleno ou Sênior, remota, PJ ou CLT, sem inglês. Quando o cadastro muda, as descartadas são reavaliadas.

Nota: `1 + 3 × cobertura dos requisitos`, mais 0,4 se for PJ, 0,3 se o nível estiver claro e 0,3 se tiver menos de 24 h. Requisito comprovado em um cargo vale 1; só citado na lista de ferramentas, 0,6; desejável pesa metade. Perde 1 ponto a vaga que cita uma cidade e não diz se é remota; alertas sem descrição ficam de fora desse desconto.
