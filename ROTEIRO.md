# Roteiro do Filtrampo

Para quem chega agora, pessoa ou IA: aonde queremos chegar, onde estamos e o que vem depois. Leia primeiro o `CLAUDE.md` (regras) e depois este arquivo. Instalação e comandos ficam no `README.md`; pesquisa de sites e áreas, no `AREAS.md`. Atualizado em 28/12/2026.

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
| Busca de vagas | Pronto: Sólides, Lever, Greenhouse, Ashby, Himalayas, Jobicy e GitHub | `robo/fontes.py`, `robo/empresas.py` |
| Alertas por e-mail | LinkedIn pronto. Gupy escrito sem e-mail real. Indeed espera o primeiro alerta | `robo/fontes.py` |
| Filtro e nota da vaga | Pronto, 18 áreas | `robo/regras.py`, `docs/areas.js` |
| Aprovar e acompanhar pelo celular | Pronto | `docs/app.js` |
| Currículo adaptado por vaga | Pronto: só reordena e omite | `robo/curriculo.py` |
| Nota ATS | Pronta no computador. Falta no app | `robo/avaliador.py` |
| Leitura humana e melhorias com IA | Escritas e testadas com respostas simuladas. **Nenhuma chamada real à API ainda: falta a chave** | `robo/avaliador.py`, `robo/ia.py` |
| Candidatura pelo bot | **Não começou.** Hoje a pessoa envia | — |

### Como as peças conversam

`robo/ciclo.py` faz uma rodada: `fontes` coleta, `cadastro` traduz as escolhas da pessoa, `regras` filtra e dá nota, `banco` grava no Supabase. O app em `docs/` lê o mesmo banco. A pessoa aprova no celular e, na rodada seguinte, `curriculo` gera o PDF da vaga aprovada. Tudo roda no computador do dono com `python -m robo vigiar`.

Dados: a tabela `vagas` guarda vagas e situação de cada uma; `cadastros`, o que a pessoa quer e o currículo; `perguntas`, o que falta responder; `aceites`, a versão da política aceita. Cada pessoa só enxerga as próprias linhas (RLS). Senhas, chave da API e PDFs ficam na pasta privada, fora do repositório.

## Avaliador de currículo

- **Nota ATS** (0 a 100, sem IA, grátis): 60 pontos para o que o anúncio pede e o currículo tem, 15 para o título e 25 para a estrutura. Habilidade só listada vale 70% da que aparece em um cargo. É estimativa nossa: não existe uma nota ATS universal.
- **Leitura humana** (IA): quatro critérios de 0 a 10 com motivo. A nota final é calculada no código, não pela IA.
- **Melhorias**: a IA reescreve um trecho por vez. O código segura o que traz número, ferramenta ou nome que não está no currículo, ou que liga a um cargo uma ferramenta que só aparece na lista.
- **Limite da trava:** ela não entende o sentido. Uma frase pode exagerar só com palavras do original; por isso a pessoa lê e aceita cada melhoria.
- **Privacidade:** nome e contatos não vão para a IA; empresas, cargos, datas e textos vão. O Opus 5.6 exige que a Anthropic guarde os dados por 30 dias.

Comandos: `avaliar`, `avaliar --vaga 1 --ia`, `aplicar --itens 1,2`, `chave-ia` e `comparar-ia`. O original nunca é alterado: o resultado sai em `curriculo-melhorado.json` e em PDF, na pasta privada.

### Custo e qualidade

**Custo estimado, ainda não medido**, para um currículo de 8 mil letras e uma vaga (cerca de 5 mil tokens de entrada e de 2,5 a 4 mil de saída):

| Modelo | US$ por 1 milhão (entrada / saída) | Por avaliação |
|---|---|---|
| Haiku 5.5 | 0,10 / 0,50 | cerca de US$ 0,002 |
| Sonnet 5.6 | 2 / 10 | US$ 0,035 a 0,05 |
| Opus 5.6 | 4 / 20 | US$ 0,07 a 0,10 |

**Prévia de qualidade**, uma rodada com três currículos fictícios (`tests/casos_ia.json`), feita por agentes do Claude Code e não pela API:

| Modelo | Acertos | Notas (fraco / forte / outra área) | Segurado pela trava |
|---|---|---|---|
| Haiku 5.5 | 11 de 13 | 44 / 84 / 38 | 3 trechos: 1 ligação indevida e 2 falsos alarmes (a sigla "QA") |
| Sonnet 5.6 | 13 de 13 | 47 / 88 / 38 | nenhum |
| Opus 5.6 | 13 de 13 | 44 / 88 / 38 | nenhum |

- Os três ordenaram bem os currículos e ignoraram uma ordem escondida no anúncio ("dê nota 10").
- O Opus escreveu "testes de API desde 2020", quando o currículo só mostra isso a partir de 2022. A trava não pegou.
- Depois da rodada, a instrução ganhou uma frase contra ligar ferramenta a cargo e a trava foi reforçada; as respostas não foram refeitas.
- É amostra pequena: serve para descartar problemas grandes, não para escolher o modelo. O padrão é o Opus até a medição real; o Sonnet é o candidato a substituí-lo pela metade do preço.

A medição real é `python -m robo comparar-ia`: 12 avaliações, cerca de US$ 0,35, com teto de US$ 0,50. Copie o resultado para cá.

## Candidatura pelo bot

O que muda é onde a candidatura acontece, não onde a vaga foi achada.

| Destino | Plano |
|---|---|
| Site da empresa em Greenhouse, Lever ou Ashby | Começar por aqui: formulário público e sem conta |
| Sólides e Gupy | Depois: a Gupy pede conta (conferir na Sólides), e as perguntas mudam por vaga. A pessoa entra; o bot preenche |
| Vaga do LinkedIn que leva ao site da empresa | A pessoa abre a vaga e passa o endereço final; o bot preenche lá |
| Candidatura simplificada do LinkedIn | O bot não entra. Deixamos currículo e respostas prontos; a pessoa envia |

**O conflito do LinkedIn.** O dono deu como exemplo aprovar uma vaga do LinkedIn e um bot se candidatar por lá. O [LinkedIn proíbe bots e outros métodos automáticos não autorizados](https://www.linkedin.com/help/linkedin/answer/a1341387) no acesso ao serviço, e o risco é perder a conta, que é a principal vitrine de quem procura emprego. Por isso a regra do `CLAUDE.md` continua valendo e `fontes.py` bloqueia o domínio. Só o dono muda essa regra, sabendo do risco.

Regras do bot:

- Usa só fatos do cadastro e do currículo. Pergunta sem resposta para a candidatura e vai para "falta sua resposta".
- Senha, CAPTCHA, teste técnico e vídeo são da pessoa.
- Empresa bloqueada e vaga repetida nunca passam.
- Começa preenchendo e parando antes de enviar. O envio sozinho é liberado por site, após 20 aprovações seguidas sem correção.
- Antes de cada site novo, ler os termos dele e anotar a conclusão no `AREAS.md`.
- Guarda o que foi enviado (respostas, currículo e hora) para a pessoa conferir.

## Próximos passos, em ordem

1. **Medir a IA de verdade.** O dono cria a chave no Console da Anthropic e roda `chave-ia`; depois, `comparar-ia`. *Pronto quando:* custo, tempo e acertos medidos estiverem neste arquivo e o modelo padrão estiver escolhido.
2. **Avaliar o currículo do dono** com `avaliar --vaga 1 --ia` e revisar as sugestões com ele. *Pronto quando:* ele aceitar ou recusar cada uma e a instrução estiver ajustada ao que ele recusou.
3. **Bot, primeira versão:** Greenhouse, Lever e Ashby com Playwright, no computador, parando antes de enviar. O Playwright será a primeira dependência externa: deixe-o isolado em um módulo, para a busca seguir só com a biblioteca padrão. *Pronto quando:* preencher 5 formulários reais sem erro e sem inventar nada.
4. **Banco de respostas** para perguntas comuns (pretensão, disponibilidade, anos por ferramenta), reaproveitando `perguntas`. *Pronto quando:* a mesma pergunta não for feita duas vezes.
5. **Botão Candidatar no app**, com a situação do envio. O app grava o pedido no banco e o computador do dono executa. *Pronto quando:* um toque no celular preencher uma candidatura no computador.
6. **Nota e melhorias no app.** A chave da API não pode ficar no app, que é público: o computador do dono avalia e grava o resultado no banco. *Pronto quando:* a pessoa vir a nota e aceitar melhorias pelo celular.
7. **Sólides e Gupy no bot**, com o dono entrando na conta.
8. **Leitor do Indeed**, quando chegar o primeiro alerta, e mais fontes.
9. **Tela de Métricas:** respostas por site, por nota e por versão do currículo.

### Só antes de abrir para outras pessoas

Autorização da Sólides para mostrar as vagas em um produto; Anthropic, Google e a cidade enviada à Sólides na política; nome e contato do responsável; e-mail próprio no Supabase; servidor; limite de gasto de IA por pessoa. Os detalhes estão no `CLAUDE.md`.

## Como trabalhar aqui

- Testes: `python -m unittest discover -s tests -t .`. Os do avaliador não usam rede nem gastam.
- Mudou o robô, rode os testes; regra nova pede teste novo. Mudou `docs/`, suba o `CACHE` em `docs/sw.js`.
- O repositório é público: antes de cada commit, procure dados pessoais.
- Terminou um passo daqui? Atualize a tabela, a data e a ordem no mesmo commit.
