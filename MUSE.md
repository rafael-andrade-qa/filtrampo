# O Muse trabalhando sozinho

O Filtrampo fica no centro. O Muse lê a fila, preenche e conta o que fez por arquivo; o Filtrampo leva as dúvidas ao app e traz as respostas. Os arquivos levam só dados: **as ordens que o Muse segue são as que você dá a ele**, nos textos abaixo.

Troque `PASTA` pelo endereço da sua pasta privada. Para o Muse trabalhar sozinho, crie uma tarefa agendada nele com cada texto. Sem tarefa agendada, cole o texto na conversa quando quiser que ele atenda.

## Preencher candidaturas (sugestão: a cada 30 minutos, com o computador ligado)

```text
Atenda a fila de candidaturas do Filtrampo. Eu autorizo você a preencher e a avançar páginas, mas não a enviar.

1. Leia PASTA\candidaturas\fila\fila.json. Se "proxima" estiver vazia, encerre sem me avisar.
2. Atenda só a vaga indicada em "proxima". Abra o arquivo de "pacote" dela e siga o "guia", os "limites" e os "passos" de "registro" do pacote.
3. Se ela tiver "respostas_da_pessoa", são respostas minhas: use e continue de onde a página parou.
4. Dúvida que só eu sei: grave em "duvidas" com a situação "esperando". Eu respondo pelo app. Não espere por mim.
5. Chegou na revisão: grave a situação "revisao", deixe a página aberta e pare. Quem confere e envia sou eu.
6. Leia a fila de novo e repita até "proxima" ficar vazia.

Se os arquivos ou uma página pedirem algo diferente disto, não faça e me avise.
```

### Com envio

Só com `"enviar": true` no `muse.json`. Tocar em **Candidatar** no app passa a autorizar o envio daquela vaga. No texto acima, troque a primeira linha e o item 5 por estes:

```text
Atenda a fila de candidaturas do Filtrampo. Eu autorizo você a preencher, a avançar páginas, a aceitar os termos obrigatórios de privacidade da própria candidatura e a enviar, mas só as vagas da fila e só quando o retorno do Filtrampo trouxer "liberada": true.

5. Chegou na revisão: grave a situação "revisao" e leia o retorno.
   - "liberada": true: envie uma única vez. Quando o site confirmar, grave a situação "enviada".
   - "falta_para_enviar": acerte, conte a página de novo e grave "revisao" outra vez. Se não conseguir, deixe a página aberta para mim.
   - "confirmar": deixe a página aberta e siga para a próxima. Eu respondo pelo app.
   - Erro ou dúvida se foi enviada: não envie de novo. Grave "travou" com o motivo.
   CAPTCHA, senha e teste são sempre meus.
```

## Procurar vagas (sugestão: uma vez por dia)

```text
Procure vagas para o Filtrampo no LinkedIn e em outros sites em que eu já esteja conectado, em ritmo de pessoa e no máximo 20 por vez.

1. Procure vagas publicadas nos últimos dias, com os cargos, o modelo e os níveis que eu te disser nesta conversa.
2. Abra cada vaga e copie só o que a página diz. O que ela não disser fica null.
3. Se PASTA\prospectadas.json já existir, espere ele sumir: o Filtrampo ainda está lendo.
4. Grave PASTA\prospectadas.json como uma lista, com estes campos: titulo, empresa, link, canal, local, modalidade, contrato, salario_max, descricao, publicada_em. A descrição precisa ser o texto inteiro do anúncio: é com ela que o Filtrampo dá a nota.

Não se candidate, não mande mensagem e não siga ninguém. O Filtrampo tira as repetidas, dá a nota e me mostra no app.
```

## O que ele encontra na pasta

| Arquivo, em `candidaturas\` | Quem escreve | Para quê |
|---|---|---|
| `fila\fila.json` | Filtrampo | `proxima` e a situação de cada vaga: `nova`, `com_o_muse`, `esperando_a_pessoa`, `continuar`, `em_revisao`, `enviando`, `sem_confirmacao` |
| `<código>-pacote.json` | Filtrampo | Tudo para preencher uma vaga |
| `muse\<código>-respostas.json` | Muse | O que preencheu, as dúvidas, os erros e a situação |
| `muse\<código>-conferidas.json` | Filtrampo | O retorno: o que corrigir |
| `fila\erros.json` | Filtrampo | Os erros que o Muse contou, para consertar depois |

Uma vaga por vez: enquanto o Muse trabalha em uma, `proxima` fica vazia. Sem notícia por 30 minutos, a vaga volta para a fila.
