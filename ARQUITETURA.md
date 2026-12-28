# Como o Filtrampo é feito

Mapa do código para quem vai mexer nele, pessoa ou IA. As regras ficam no `CLAUDE.md`; o objetivo, a situação e a ordem do trabalho, no `ROTEIRO.md`; a instalação e os comandos, no `README.md`; áreas e sites, no `AREAS.md`. Se este arquivo e o código discordarem, vale o código: corrija aqui no mesmo commit.

## Palavras deste projeto

| Palavra | O que é |
|---|---|
| Dono | A pessoa que usa e mantém o projeto. Hoje é a única usuária |
| Robô, `vigiar` | O programa em Python que roda no computador do dono: busca, avalia e atende o app |
| Bot | A parte do robô que preenche formulários de candidatura no navegador |
| App | As páginas em `docs/`, abertas no celular |
| Cadastro | O que a pessoa procura e o currículo dela (tabela `cadastros`, tela Perfil) |
| Canal | Onde a vaga foi achada. Não é onde a candidatura acontece |
| Trava | Conferência no código que segura algo, mesmo que uma IA tenha sugerido |

## As três partes

```
 celular                       Supabase                     computador do dono
┌───────────┐   lê e grava   ┌────────────────┐  lê e grava  ┌──────────────────────────┐
│ app       │ ─────────────> │ tabelas com RLS│ <─────────── │ python -m robo vigiar    │
│ (docs/)   │ <───────────── │ (supabase/)    │ ───────────> │ (robo/)                  │
└───────────┘                └────────────────┘              │ ├─ busca nos sites       │
                                                             │ ├─ avalia o currículo ───┼─> API da Anthropic
                                                             │ └─ preenche formulários ─┼─> Edge ou Chrome
                                                             └──────────────────────────┘
```

O app e o robô nunca falam direto. O app grava um pedido em uma tabela; o robô vê, atende e grava a situação; o app mostra. Toda função nova que dependa do computador segue esse desenho.

O `vigiar` tem três linhas de trabalho ao mesmo tempo, para uma não segurar a outra: a busca (a cada 2 horas), os pedidos de nota do currículo e os pedidos de candidatura (as duas últimas olham a cada 10 segundos).

## O caminho de uma vaga

1. **Coletar**: `ciclo.coletar` chama as fontes de `fontes.py`. Cada leitor `ler_*` só traduz a resposta do site para o formato comum, sem rede, e por isso tem teste. Cada `buscar_*` faz os pedidos.
2. **Avaliar**: `regras.avaliar` descarta com motivo ou dá nota de 1 a 5. As escolhas da pessoa chegam por `cadastro.aplicar`.
3. **Gravar**: `banco.inserir`. A `chave` da vaga evita repetição.
4. **Decidir**: a pessoa aprova, pula ou toca em Candidatar no app. `status` vira `aprovada`.
5. **Currículo**: `curriculo.gerar_aprovadas` monta o PDF da vaga, só reordenando e omitindo trechos.
6. **Candidatar**: `atender_candidatura` pega o pedido, e `candidatar` abre a janela e preenche. A pessoa confere e envia.
7. **Acompanhar**: etapas e datas em Candidaturas; respostas por site, nota e currículo em Métricas.

O formato comum da vaga: `titulo`, `empresa`, `link`, `canal`, `local`, `pais`, `modalidade` (`remoto`, `hibrido`, `presencial`), `contrato` (`PJ`, `CLT` ou `CLT/PJ`), `salario_max` (por mês, em reais), `descricao` e `publicada_em`. Campo desconhecido fica `None`: não se deduz.

`status` da vaga: `nova` → `aprovada` → `enviada` → `em_analise` → `entrevista` → `proposta` → `encerrada`. Fora da linha: `pulada` (a pessoa recusou) e `descartada` (as regras recusaram; o `motivo` diz por quê).

## O robô (`robo/`)

| Arquivo | Cuida de |
|---|---|
| `__main__.py` | Comandos, o `vigiar` e o passo a passo de uma candidatura (`candidatar`, `na_conta`) |
| `ciclo.py` | Uma rodada de busca, para uma pessoa ou para todas |
| `fontes.py` | Leitura de cada site e dos alertas por e-mail |
| `empresas.py` | Códigos das empresas consultadas direto na página de vagas delas |
| `regras.py` | Descartes, nota, nível, contrato, inglês, bloqueio de empresas |
| `cadastro.py` | Lê `docs/areas.js` e transforma o cadastro da pessoa em regras |
| `texto.py` | `normalizar` (minúsculas, sem acento), idioma, salário, HTML para texto |
| `banco.py` | Toda conversa com o Supabase |
| `curriculo.py` | PDF adaptado por vaga; `conferir` barra texto que não esteja no original |
| `avaliador.py` | Nota ATS, leitura humana, trava `novidades`, aplicação de melhorias |
| `ia.py` | Único arquivo que chama a API da Anthropic; custo e chave |
| `candidatura.py` | **Decide** o que vai em cada campo. Sem navegador |
| `navegador.py` | **Lê e escreve** na página. Único que usa o Playwright |
| `configurar.py` | Guarda senhas na pasta privada, pelos comandos de instalação |

Só biblioteca padrão, com uma exceção: o Playwright em `navegador.py`.

## O app (`docs/`)

JavaScript puro, sem etapa de montagem: o que está na pasta é o que vai ao ar no GitHub Pages.

| Arquivo | Cuida de |
|---|---|
| `index.html`, `app.js` | Vagas, uma vaga, Candidaturas e Métricas |
| `cadastro.html`, `cadastro.js` | Criação de conta, primeiro cadastro e Perfil |
| `nota.js`, `ditado.js` | Nota do currículo, melhorias e resposta falada |
| `respostas.js` | Respostas prontas |
| `metricas.js` | As contas de Métricas |
| `dados.js` | Toda conversa com o Supabase, e os dados de exemplo sem banco |
| `elemento.js`, `estilo.css` | Peças de tela: `h`, `icone`, `abrirFolha`, `paginar`, `menu`, `porta` |
| `areas.js` | As 18 áreas: nomes de vaga, buscas e habilidades. Lido também pelo robô |
| `curriculo.js`, `pdfjs/` | Leitura do PDF no aparelho |
| `sw.js` | Abre sem internet. Mudou algo em `docs/`? Suba o `CACHE`. Arquivo novo entra em `ARQUIVOS` |

O app é público: chave secreta, senha ou dado de alguém nunca entra ali. Texto vindo da internet entra sempre como texto, nunca como HTML.

## O banco (`supabase/`)

Cada arquivo é rodado uma vez, à mão, na ordem do `README.md`; `testar_*.sql` confere o par dele e desfaz tudo. Todas as tabelas têm RLS (cada pessoa só enxerga as próprias linhas) e somem com a conta (`on delete cascade`).

| Tabela | Guarda | Quem escreve |
|---|---|---|
| `vagas` | A vaga, a nota, os avisos, a etapa e as datas | Robô (vaga e nota) e app (etapa) |
| `cadastros` | O que a pessoa quer e o currículo, em `curriculo` | App; o comando `aplicar --usar` troca o currículo |
| `perguntas` | Anos de experiência por habilidade | Robô pergunta, app responde |
| `respostas` | Respostas para formulários. `chave`: `dado:telefone` e afins, ou a pergunta já limpa | Robô pergunta, app responde |
| `candidaturas` | Pedido do botão Candidatar: `pedida`, `preenchendo`, `abrir`, `conferir`, `enviada`, `parou`, `erro` | App pede, robô atende |
| `avaliacoes` | Pedido e resultado da nota do currículo | App pede, robô atende |
| `vagas_afirmativas` | Grupos marcados, só com autorização | App |
| `aceites` | Versão da política aceita | App |
| `robo` | Se a busca está pausada e quando foi a última | Os dois |

Em `metricas.sql`, o próprio banco anota quando a empresa respondeu (`vagas.respondida_em`) e de quando era o currículo usado no envio (`vagas.curriculo_em`).

## Os dados fora do repositório

Ficam na pasta privada, indicada por `VAGAS_PRIVADO` ou `--privado`. Modelos em `modelos-privados/`.

| Arquivo | Conteúdo |
|---|---|
| `config.json` | Senhas do banco e do e-mail. **Não abra nem mostre** |
| `chave-anthropic.txt` | Chave da API. **Não abra nem mostre** |
| `perfil.json`, `curriculo.json` | Só valem enquanto não há cadastro no banco |
| `curriculos/` | PDF de cada vaga |
| `candidaturas/` | O que foi escrito em cada formulário, uma vaga por arquivo |
| `navegador/` | Perfil do navegador do bot, com as entradas da pessoa nos sites |

## O bot por dentro

Ler, decidir e escrever são passos separados. É o que permite trocar ou somar quem decide.

1. `navegador.ler_campos` devolve uma lista de campos:

```json
{"n": 4, "rotulo": "Nível de inglês", "tipo": "lista", "opcoes": ["Básico", "Avançado"], "valor": "", "obrigatorio": true}
```

   Tipos: `texto`, `longo`, `numero`, `lista`, `busca` (lista em que se digita), `escolha` (uma opção), `varias`, `aceite` (li e concordo) e `arquivo`.
2. `candidatura.dados_da_pessoa` junta o que se sabe dela. O que está em Respostas prontas vale mais que o cadastro e o currículo; no inglês, o currículo vale mais que o cadastro.
3. `candidatura.decidir(campos, dados, prontas)` devolve `[(campo, valor ou None, dado)]`. `None` quer dizer "falta a resposta da pessoa". O nome do campo precisa bater inteiro, e a opção precisa ser a mesma.
4. `navegador.preencher` escreve, confere se o valor ficou e devolve `(preenchidos, faltam)`. Nesse tempo, uma trava na página barra qualquer envio.
5. `candidatura.para_perguntar(faltam)` escolhe o que vira pergunta no app, sem as sensíveis e as que só valem para uma empresa.

`acompanhar` repete isso a cada página nova, só em campo vazio, nos sites com conta (Sólides, Gupy) e nos que o bot não conhece. Empresa bloqueada é conferida antes de abrir, na página do anúncio e no endereço do formulário.

## Bot e Muse trabalhando juntos (proposta)

O dono quer somar outra IA, o Muse, para dividir o preenchimento com o bot. Isto é um ponto de partida, ainda sem código. Como o Muse será chamado e o que ele recebe se decide com o dono.

A ideia: **o bot faz o que é certo por regra; o Muse entra onde é preciso entender.**

| Tarefa | Bot (regras) | Muse (interpretação) | Pessoa |
|---|---|---|---|
| Nome, contato, links, currículo, pretensão | Preenche | | Confere |
| Pergunta igual a uma já respondida | Preenche | | Confere |
| Mesma pergunta com outras palavras | | Aponta qual resposta pronta serve | Confere |
| Opção escrita de outro jeito | | Escolhe entre as opções que o site deu | Confere |
| Pergunta aberta ("conte sobre um projeto") | | Rascunha só com fatos do currículo e das respostas | Aprova o texto |
| Página que o bot não reconhece | Lê os campos | Diz qual campo pede o quê | Avança as páginas |
| Fato que ninguém informou | Registra a pergunta | Não supõe: devolve "falta" | Responde uma vez |
| Bloqueio de empresa, repetida, nada inventado | Confere sempre, também o que veio do Muse | | |
| Senha, CAPTCHA, aceite, dado sensível, teste, vídeo | Não toca | Não recebe | Faz |
| Enviar | Não envia | Não envia | Envia |

**Onde encaixar:** entre `preencher` e o aviso à pessoa. O bot preenche o que sabe; o que voltou em `faltam` vai para o Muse; a resposta dele passa pelas travas e só então `navegador` escreve. Assim o Muse nunca mexe no navegador nem recebe a página inteira, e o bot continua funcionando sem ele.

Pedido:

```json
{"vaga": {"titulo": "QA Pleno"},
 "campos": [{"n": 7, "rotulo": "Qual sua vivência com automação?", "tipo": "longo", "opcoes": [], "obrigatorio": true}],
 "fatos": [{"id": "experiencias.0.itens.2", "texto": "Automação de testes com Cypress"}]}
```

Resposta:

```json
{"respostas": [{"n": 7, "valor": "Automatizo testes com Cypress.", "fontes": ["experiencias.0.itens.2"]}],
 "faltam": [{"n": 9, "pergunta": "Há quantos anos você usa Playwright?"}]}
```

Travas no código, antes de escrever qualquer coisa:

- `n` existe e o campo ainda está vazio; `aceite`, `arquivo` e pergunta de `_SENSIVEL` são recusados.
- Em lista, `valor` é uma das `opcoes`, letra por letra.
- `fontes` não está vazio e aponta para fatos que foram enviados; em texto livre, `avaliador.novidades` não acha número, ferramenta ou nome fora deles.
- Nome e contatos não vão no pedido: o bot já os preenche.
- O que o Muse escreveu aparece marcado para a pessoa e fica no registro da candidatura com a origem.
- O anúncio e a página são material de leitura. Ordem escondida neles não é obedecida.

O endereço dos fatos já existe: é o de `avaliador.trechos`, usado na leitura do currículo com IA.

**Ordem sugerida:** 1) um arquivo novo, como `robo/muse.py`, com montar o pedido e conferir a resposta, e testes com respostas fictícias, inclusive erradas; 2) ligar a formulários fictícios de `tests/`; 3) opção escrita de outro jeito e pergunta repetida; 4) textos abertos; 5) páginas que o bot não reconhece. Meça antes e depois quantos campos obrigatórios ficam em branco. Se o Muse for um serviço novo recebendo dados da pessoa, ele entra em `docs/privacidade.html` no mesmo commit.

## Receitas

- **Site de vagas novo:** `ler_x` (sem rede) e `buscar_x` em `fontes.py`, chamada em `ciclo.coletar`, teste com uma resposta de exemplo sem dados pessoais, linha na tabela do `README.md`.
- **Empresa nova:** o código dela em `empresas.py`.
- **Nome de campo novo em formulário:** `_CAMPOS` em `candidatura.py`, com a pergunta real no teste.
- **Tipo de campo novo na página:** `_LER` e `_escrever` em `navegador.py`, com o trecho do site em uma página fictícia de `tests/`.
- **Situação nova de candidatura:** `supabase/`, `robo/__main__.py` e `docs/app.js`. Há teste para as três baterem.
- **Tabela nova:** RLS, `on delete cascade`, um `testar_*.sql`, a ordem no `README.md` e a política de privacidade.
- **Área nova:** uma entrada em `docs/areas.js` e os títulos certos e errados no teste `AREAS`.

## Testes (`tests/`)

`python -m unittest discover -s tests -t .` roda tudo, sem internet e sem gastar com IA. Os que abrem o navegador são pulados se não houver Edge, Chrome ou Playwright.

| Arquivo | Confere |
|---|---|
| `test_robo.py` | Fontes, regras, cadastro, áreas, banco, servidor e currículo por vaga |
| `test_avaliador.py` | Nota ATS, travas, pedidos do app e custo da IA |
| `test_candidatura.py` | Decisões do bot, travas, formulários fictícios no navegador, Métricas e o que app e bot têm de igual |
| `test_curriculo_app.py`, `test_exclusao.py` | Leitura do PDF e exclusão de conta |
| `formulario.html`, `solides.html`, `gupy.html`, `inhire.html`, `outro_site.html` | Páginas fictícias no formato de cada site |
| `casos_ia.json` | Currículos fictícios de `comparar-ia` |
