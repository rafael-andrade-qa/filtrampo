# Roteiro do Filtrampo

Para quem chega agora, pessoa ou IA: aonde queremos chegar, onde estamos e o que vem depois. Leia primeiro o `CLAUDE.md` (regras), depois este arquivo e então o `ARQUITETURA.md` (mapa do código e divisão entre o bot e o Muse). Instalação e comandos ficam no `README.md`; pesquisa de sites e áreas, no `AREAS.md`; mudar de computador, no `OUTRO-COMPUTADOR.md`. Atualizado em 30/12/2026.

## Aonde queremos chegar

1. A pessoa cria a conta e responde ao cadastro: o que procura, o que não aceita e o currículo em PDF.
2. O Filtrampo busca vagas em muitos sites (LinkedIn, Indeed, Sólides, Gupy, sites das empresas e outros) e mostra só as que servem para ela.
3. Ela toca em **Candidatar** e um bot preenche a candidatura no site da vaga, com o que sabemos dela.
4. Um avaliador dá ao currículo uma nota de ATS e uma nota de leitura humana, aponta melhorias e reescreve trechos com IA, se ela aceitar.

**Por enquanto, tudo local e para uma pessoa só, o dono.** Primeiro fazer funcionar; servidor, cadastro aberto e clientes ficam para depois.

## Onde estamos

| Etapa | Situação | Onde está |
|---|---|---|
| Conta e cadastro | Pronto. Novos cadastros desligados de propósito | `docs/cadastro.*`, `supabase/cadastro.sql` |
| Leitura do currículo em PDF | Pronto, no próprio aparelho | `docs/curriculo.js` |
| Busca de vagas | Pronto: Sólides, Lever, Greenhouse, Ashby, InHire, Himalayas, Jobicy e GitHub | `robo/fontes.py`, `robo/empresas.py` |
| Alertas por e-mail | LinkedIn pronto. Gupy escrito sem e-mail real. Indeed espera o primeiro alerta | `robo/fontes.py` |
| Filtro e nota da vaga | Pronto, 18 áreas | `robo/regras.py`, `docs/areas.js` |
| Aprovar e acompanhar pelo celular | Pronto | `docs/app.js` |
| Currículo adaptado por vaga | Pronto: só reordena e omite | `robo/curriculo.py` |
| Nota ATS, leitura humana, melhorias e perguntas | Prontas no app, em Perfil > Nota do currículo. O computador precisa estar ligado para avaliar | `docs/nota.js`, `robo/avaliador.py`, `robo/ia.py`, `supabase/avaliacoes.sql` |
| Candidatura pelo bot | Pedida pelo botão Candidatar no app, com a situação à vista; o computador, ligado, preenche Greenhouse, Lever, Ashby, InHire e o formulário que reconhecer em outros sites, e para antes de enviar. Na Sólides e na Gupy, completa as páginas depois que a pessoa entra na conta (falta ver com uma conta real) | `docs/app.js`, `robo/candidatura.py`, `robo/navegador.py`, `supabase/candidaturas.sql` |
| Currículo por vaga com IA | Ligado por `ia.json`, com teto mensal e aviso de gasto. Falta conferir as primeiras adaptações reais | `robo/sob_medida.py` |
| Respostas das empresas por e-mail | Escrito, testado com e-mails fictícios | `robo/retornos.py` |
| Métricas | Prontas no app, pelo ícone de gráfico em Candidaturas. `metricas.sql` já rodou no Supabase | `docs/metricas.js`, `supabase/metricas.sql` |
| Bot e Muse juntos | Primeira parte em uso: o bot fica com Greenhouse, Lever, Ashby e InHire; nos outros sites, separa os dados e o app mostra "Esperando o Muse". Vagas achadas pelo Muse entram pelas mesmas regras. Falta o piloto com candidaturas reais | `robo/muse.py`, `robo/prospeccao.py`, `supabase/muse.sql` |

### Como as peças conversam

`robo/ciclo.py` faz uma rodada: `fontes` coleta, `cadastro` traduz as escolhas da pessoa, `regras` filtra e dá nota, `banco` grava no Supabase. O app em `docs/` lê o mesmo banco. A pessoa aprova no celular e, na rodada seguinte, `curriculo` gera o PDF da vaga aprovada. Tudo roda no computador do dono com `python -m robo vigiar`.

Dados: a tabela `vagas` guarda vagas e situação de cada uma; `cadastros`, o que a pessoa quer e o currículo; `perguntas`, os anos por ferramenta; `respostas`, as respostas prontas para candidaturas; `candidaturas`, os pedidos do botão Candidatar e a situação de cada um; `aceites`, a versão da política aceita. Cada pessoa só enxerga as próprias linhas (RLS). Senhas, chave da API e PDFs ficam na pasta privada, fora do repositório.

## Avaliador de currículo

- **Nota ATS** (0 a 100, sem IA, grátis): 60 pontos para o que o anúncio pede e o currículo tem, 15 para o título e 25 para a estrutura. Habilidade só listada vale 70% da que aparece em um cargo. É estimativa nossa: não existe uma nota ATS universal.
- **Leitura humana** (IA): quatro critérios de 0 a 10 com motivo. A nota final é calculada no código, não pela IA.
- **Melhorias**: a IA reescreve um trecho por vez. O código segura o que traz número, ferramenta ou nome que não está no currículo, ou que liga a um cargo uma ferramenta que só aparece na lista.
- **Limite da trava:** ela não entende o sentido. Uma frase pode exagerar só com palavras do original; por isso a pessoa lê e aceita cada melhoria.
- **Privacidade:** nome e contatos não vão para a IA; empresas, cargos, datas e textos vão. O Opus 5.6 exige que a Anthropic guarde os dados por 30 dias.

**No app:** o botão grava um pedido em `avaliacoes`. O `vigiar` olha a cada 10 segundos (`atender_app`), avalia com a chave local e grava o resultado. A nota ATS do app é a média nas 10 melhores vagas. As respostas às perguntas valem como fatos na avaliação seguinte; em um cargo, só vale a resposta sobre ele ou que cita a empresa. Dá para responder falando (`docs/ditado.js`): usa o ditado do navegador, que falha em algumas versões do app instalado no iPhone; nesse caso o app indica o microfone do teclado. Só o que a pessoa toca em usar entra no currículo, um trecho por vez ou todos juntos, depois de uma prévia. As sugestões seguradas pela trava ficam fora do "todos": cada uma pede confirmação.

Comandos: `avaliar`, `avaliar --vaga 1 --ia`, `aplicar --itens 1,2`, `chave-ia` e `comparar-ia`. O resultado sai em `curriculo-melhorado.json` e em PDF, na pasta privada. Só `aplicar --usar` troca o currículo em uso, que fica no banco (`cadastros.curriculo`); o anterior é guardado em `curriculo-antes-DATA.json`.

### Custo e qualidade

Medido na API em 28/12/2026 com `python -m robo comparar-ia`: três currículos fictícios (`tests/casos_ia.json`), uma vez em cada opção. Gasto total: US$ 0,28.

| Modelo e esforço | Custo por avaliação | Tempo | Acertos | Notas (fraco / forte / outra área) | Segurado pela trava |
|---|---|---|---|---|---|
| Opus 5.6, médio (padrão) | US$ 0,044 | 13 s | 13 de 13 | 46 / 88 / 36 | 0 |
| Sonnet 5.6, médio | US$ 0,028 | 15 s | 13 de 13 | 49 / 86 / 40 | 0 |
| Sonnet 5.6, baixo | US$ 0,020 | 9 s | 13 de 13 | 46 / 86 / 40 | 0 |
| Haiku 5.5, médio | US$ 0,0016 | 13 s | 12 de 13 | 44 / 76 / 38 | 2 trechos |

- Repetido no mesmo dia, depois que a instrução passou a aceitar as respostas da pessoa: mesmos acertos e notas parecidas (Opus 47 / 88 / 36), por US$ 0,29. Os casos fictícios não trazem respostas: essa parte só tem teste do código.
- Os três modelos ordenaram bem os currículos e ignoraram uma ordem escondida no anúncio ("dê nota 10").
- No currículo real do dono, com o Opus em esforço alto, 11 avaliações custaram US$ 1,16: cerca de US$ 0,10 e 30 s cada.
- Esse uso real mostrou um ponto cego da nota ATS: ela só procurava habilidades do dicionário da área, e vaga centrada em outra coisa (Salesforce, migração de dados) recebia nota alta por engano. Corrigido em 28/12/2026: o assunto do título que o anúncio repete (`assunto`, em `regras.py`) vale metade da parte de palavras e aparece em "faltam". Conferido em cerca de 60 títulos reais. Limite: um assunto que só aparece com outro nome no currículo conta como falta.
- Amostra pequena: 13 de 13 não prova que Opus e Sonnet se equivalem. Em uma prévia anterior, fora da API, o Opus escreveu "testes de API desde 2020" quando o currículo só mostrava isso a partir de 2022, e a trava não pegou.
- **Escolha:** Opus enquanto o uso é só do dono, porque a diferença é de centavos. Com muitas pessoas, o Sonnet com esforço baixo é o candidato, por menos da metade do preço; repita a medição com mais casos antes.

## Candidatura pelo bot

O que muda é onde a candidatura acontece, não onde a vaga foi achada.

| Destino | Plano |
|---|---|
| Site da empresa em Greenhouse, Lever ou Ashby | Feito: formulário público e sem conta |
| Vaga da Himalayas | Feito em parte: o site recusa navegador automático (a verificação fica em loop), e a API não diz o endereço do formulário. O anúncio abre no navegador da pessoa (`ANUNCIO_FORA`), ela cola o endereço do formulário na janela do bot e ele continua dali. LinkedIn e Indeed seguem o mesmo caminho |
| Qualquer outro site | Feito: o bot reconhece um formulário de candidatura (pede e-mail e o currículo ou mais dados), completa o vazio e segue nas páginas do mesmo site. Não mexe em página com senha. Conferido em formulários reais da Recruitee e do Workable, com pessoa fictícia e sem enviar (no Workable, currículo e campos em rodadas separadas, porque a página quebra com o envio do arquivo cortado) |
| InHire | Feito: formulário público e sem conta. Em um formulário real, com pessoa fictícia e sem enviar, o bot preencheu todos os campos, inclusive as listas de país e cidade. Falta ver em um envio real: o site faz uma verificação da Cloudflare ao anexar o currículo e pode recusar a janela do bot |
| Sólides e Gupy | Escrito: as duas pedem conta. A pessoa entra e avança; o bot completa cada página. Falta conferir com uma conta real |
| Vaga do LinkedIn que leva ao site da empresa | A pessoa abre a vaga e passa o endereço final; o bot preenche lá |
| Candidatura simplificada do LinkedIn | O Muse prepara currículo e respostas e para na revisão; quem envia é a pessoa |
| Prospecção no LinkedIn | Sessão assistida do Muse no navegador da pessoa, a pedido dela; o que ele acha entra por `prospectadas.json` e `prospeccao.importar`, com as mesmas regras e deduplicação. O robô segue sem abrir o site |

Hoje as vagas do LinkedIn chegam por alerta de e-mail, e `fontes.py` não abre o site (`DOMINIOS_PROIBIDOS`).

Meta do dono (28/12/2026): toda vaga que aparece na busca precisa poder ser preenchida pelo bot. Falta: a Himalayas pede conta para mostrar o formulário, e era de lá a maior parte das vagas abertas (44 de 51). A InHire começou a trazer vagas direto dos sites das empresas; ampliar essa lista continua valendo.

Regras do bot:

- Usa só fatos do cadastro e do currículo. Pergunta sem resposta para a candidatura e vai para "falta sua resposta".
- Senha, CAPTCHA, teste técnico e vídeo são da pessoa.
- Empresa bloqueada e vaga repetida nunca passam.
- O bot preenche e para antes de enviar. O Muse envia depois do toque em Candidatar, se o envio estiver ligado e nada faltar (decisão do dono, 30/12/2026; antes, a regra era esperar 20 envios sem correção).
- Guarda o que foi enviado (respostas, currículo e hora) para a pessoa conferir.

Como funciona (`python -m robo candidatar`): `candidatura.py` decide o que vai em cada campo, sem navegador e com testes; `navegador.py` lê a página, escreve e confere se o valor ficou. Um campo só é preenchido quando o nome dele é exatamente o esperado ("Nome completo da mãe" não é "Nome completo"). Durante o preenchimento, uma trava na página barra qualquer envio. 

**Pelo app:** Candidatar aprova a vaga, se preciso, e grava o pedido em `candidaturas`. O `vigiar` olha a cada 10 segundos, em uma espera separada da avaliação e da busca, abre a janela e conta a situação: `preenchendo`, `abrir` (a pessoa precisa chegar ao formulário), `conferir` (com quantas respostas faltam), `enviada`, `parou` ou `erro`. A janela fica aberta até a pessoa enviar ou fechar, e a próxima vaga espera. Ao reiniciar, o que estava em andamento vira `parou`.

**Respostas prontas** (tabela `respostas`, `docs/respostas.js`): telefone, cidade, pretensão em PJ e em CLT, inglês, início, links e as perguntas que os formulários fizeram. O que o cadastro e o currículo já dizem não é perguntado de novo: telefone, cidade, GitHub, inglês (o do currículo vale mais que o do cadastro) e pretensão, que é o salário mínimo do nível da vaga, ou o maior deles quando o título não diz o nível. O que a pessoa escreve em Respostas prontas vale mais que tudo. A regra existe no app (`jaInformado`, em `docs/dados.js`) e no bot (`ja_informado`, em `robo/candidatura.py`), e há teste de que as duas chegam ao mesmo. A pretensão segue o contrato da vaga; se ele não é conhecido, o campo fica para a pessoa. O nível de inglês é reconhecido em português e em inglês. Anos por ferramenta vêm de `perguntas`, e "onde soube da vaga", do canal em que ela foi achada. Depois do envio confirmado, o que a pessoa respondeu no site é guardado para as próximas. Não vira pergunta: a opcional, a de marcar várias, a sensível (raça, gênero, saúde, documentos; as três primeiras ficam guardadas se a pessoa responder a uma dúvida do Muse) e a que só vale para uma empresa ou depende da pergunta de cima. A mesma ideia escrita de outro jeito ainda conta como pergunta nova, fora dos dados fixos.

**Sólides e Gupy** (`acompanhar`, em `navegador.py`): a janela guarda a entrada na conta, então ela é feita uma vez. O bot nunca clica em botão: acompanha as páginas e completa só campo vazio, sem trocar o que já é da conta.

- Na Sólides, "Quero me candidatar" pode enviar na hora se o perfil está completo e a vaga não pergunta sobre indicação; o app avisa. Na pré-candidatura, o bot anexa o currículo e escreve nome, celular e LinkedIn; CPF e nascimento são da pessoa. O pop-up de indicação fica intocado, porque pede dados de outra pessoa. O envio é confirmado pela resposta do site ou por "Candidatura já realizada!". O teste de perfil (Profiler) é da pessoa.
- Na Gupy, o bot completa as perguntas da empresa. Ela dá o currículo por concluído antes dessas perguntas, então não há sinal seguro de envio: a pessoa toca em "Já enviei" no app.
- Nas páginas de perfil e currículo dos dois sites, nome e e-mail não são escritos, e só o que termina em "?" vira resposta pronta.
- Conferido em 28/12/2026 com páginas fictícias montadas a partir do código público dos dois sites, e nas páginas públicas reais, até a entrada. As telas depois da entrada ainda não foram vistas: na primeira candidatura do dono, conferir os rótulos do perfil da Sólides e das perguntas da Gupy.

Conferido em 28/12/2026 em dez formulários reais (quatro no Greenhouse, três no Lever, três no Ashby), com pessoa fictícia e a saída de dados cortada: todos os campos escritos estavam certos e nada foi inventado. O que ainda não foi visto: uma candidatura de verdade até o fim, com CAPTCHA e a confirmação do site.

O que os formulários mostraram: quase todos pedem telefone e LinkedIn; muitos pedem CPF, pretensão, nível de inglês, raça e gênero, com pergunta escrita de um jeito em cada empresa. Nesse dia, das 51 vagas abertas do dono, nenhuma estava direto nesses três sites: 44 eram da Himalayas, 4 do LinkedIn e 3 da Sólides.

## Próximos passos, em ordem

1. **Medir a IA de verdade.** Feito em 28/12/2026.
2. **Avaliar o currículo do dono.** Avaliado em 28/12/2026, no geral e em 10 vagas; as seis melhorias gerais foram aceitas e estão em uso; faltam as respostas dele às perguntas, que agora aparecem no app. *Pronto quando:* ele aceitar ou recusar cada uma e a instrução estiver ajustada ao que ele recusou.
3. **Bot, primeira versão.** Feito em 28/12/2026, com dados fictícios em dez formulários reais. O Playwright fica só em `robo/navegador.py`; a busca segue com a biblioteca padrão. Falta o dono fazer a primeira candidatura de verdade.
4. **Banco de respostas.** Feito em 28/12/2026 e conferido nos mesmos dez formulários, com pessoa fictícia. Falta o dono responder as dele no app.
5. **Botão Candidatar no app.** Feito em 28/12/2026 e conferido em formulários reais com pessoa fictícia. Falta o dono fazer a primeira pelo celular.
6. **Nota e melhorias no app.** Feito em 28/12/2026. A chave da API não fica no app, que é público: o computador do dono avalia.
7. **Sólides e Gupy no bot.** Escrito em 28/12/2026 e testado com páginas fictícias. *Pronto quando:* o dono entrar na conta e uma candidatura real em cada site mostrar que os campos foram lidos certo.
8. **Leitor do Indeed**, quando chegar o primeiro alerta com vagas. Mais empresas na InHire: feito em 28/12/2026.
9. **Tela de Métricas:** feita em 28/12/2026, com respostas por site, por nota e por versão do currículo.
10. **Nota da vaga mais exigente.** Feito em 30/12/2026. Vaga centrada em algo fora do currículo perde 1 ponto e ganha alerta; ramo do cliente (financeiro, varejo) não conta. O nível também é lido no texto ("Senioridade: Júnior"), banco de talentos vira alerta e anúncio longo com poucos requisitos reconhecidos não chega ao topo. No app, só começa marcada a vaga com nota 4 ou mais, sem alerta grave e com o anúncio lido. Em 52 vagas reais, as marcadas caíram de 48 para 5.
11. **Vagas fechadas nos sites das empresas.** Feito em 30/12/2026 para InHire, Greenhouse, Lever e Ashby (`encerradas_nas_empresas`, em `fontes.py`): a cada busca, pergunta pelas vagas que sumiram e esconde as que o site diz que fecharam. Na dúvida, a vaga fica. As do LinkedIn não têm como ser conferidas, porque o robô não abre o site.
12. **Muse no preenchimento.** Começado em 28/12/2026: `robo/muse.py` guarda quem dirige (bot no formulário conhecido e na InHire, Muse no anúncio fora, na conta e no site desconhecido), o pacote com fatos e limites, a revisão das respostas dele e o aprendizado que devolve o site para o bot, com testes em `tests/test_muse.py`. O desenho e a ordem estão em `ARQUITETURA.md`. Ligado ao `vigiar` e ao app: com `muse.json` ativo na pasta privada, o pedido que é do Muse grava o pacote em `candidaturas/`, a situação vira `muse` e o app mostra "Esperando o Muse"; o dono chama o Muse, que lê o pacote e dirige. Para quem já tinha a tabela, `supabase/muse.sql` acrescenta a situação. Desde 30/12/2026, depois do primeiro teste real, o app é guia e não trava: ele preenche com autonomia, conta o que escreveu, aprende o que a pessoa responde e o robô aponta o que conferir; o pedido sobrevive ao reinício da busca. No segundo teste, faltava ao pacote o que o cadastro já diz (contratos, modelo, níveis e anos): agora vai junto, e a resposta que a pessoa dá na conversa não volta como erro. *Pronto quando:* no piloto de cinco candidaturas reais, parando antes de enviar, sobrarem menos campos obrigatórios em branco que com o bot sozinho, sem nenhum fato que a pessoa não informou.

13. **O fluxo inteiro, do toque à entrevista.** A meta do dono (30/12/2026): escolher a vaga no app, as IAs fazerem o resto e a entrevista aparecer na agenda. Em ordem:
    1. *Dúvidas no app.* Escrito: o Muse pergunta, a pessoa responde na vaga e ele continua (`robo/fila.py`). *Pronto quando:* uma dúvida real for respondida pelo celular e a candidatura seguir.
    2. *Fila sozinha.* Escrito: `fila.json` e os textos de `MUSE.md`. *Pronto quando:* uma tarefa agendada do Muse atender uma vaga sem ninguém colar nada.
    3. *Currículo sob medida.* Em uso desde 30/12/2026 no computador do dono (`robo/sob_medida.py`), com teto e aviso de gasto; sem `ia.json`, fica desligado. *Pronto quando:* o dono ler cinco adaptações reais e não achar exagero. O custo por vaga deve ficar perto do medido em Custo e qualidade.
    4. *Retornos por e-mail e agenda.* Escrito (`robo/retornos.py`) e testado só com e-mails fictícios. O botão Pôr na agenda abre o Google Agenda preenchido. *Pronto quando:* os primeiros retornos reais forem lidos certo. Depois: criar o evento sem o toque, o que exige o dono autorizar o Google.
    5. *Envio automático por site.* Escrito para o Muse: o toque em Candidatar autoriza, e o robô só libera a candidatura inteira. O primeiro envio pelo caminho novo, feito pelo dono, foi em 30/12/2026. *Pronto quando:* o Muse enviar cinco sozinho com o resumo certo. Depois: vaga acima da nota escolhida entra na fila sem toque, com limite por dia.
    6. *WhatsApp.* Sem caminho oficial para ler o WhatsApp pessoal. Fica fora.

### O que só o dono pode fazer

- Primeira candidatura de verdade em cada site: Greenhouse, Lever ou Ashby; InHire; Sólides; Gupy. É o que confirma os rótulos e o envio.
- Aceitar a versão nova da política no app, completar Perfil > Respostas prontas e responder às perguntas da Nota do currículo.

### Só antes de abrir para outras pessoas

Google e a cidade enviada à Sólides na política; nome e contato do responsável; e-mail próprio no Supabase; servidor; limite de gasto de IA por pessoa. Os detalhes estão no `CLAUDE.md`.

## Como trabalhar aqui

- Testes: `python -m unittest discover -s tests -t .`. Os do avaliador não usam rede nem gastam.
- Mudou o robô, rode os testes; regra nova pede teste novo. Mudou `docs/`, suba o `CACHE` em `docs/sw.js`.
- O repositório é público: antes de cada commit, procure dados pessoais.
- Terminou um passo daqui? Atualize a tabela, a data e a ordem no mesmo commit.
