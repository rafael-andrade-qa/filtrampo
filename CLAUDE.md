# Contexto do projeto

Sistema pessoal para buscar vagas de QA, avaliar, aprovar pelo celular e acompanhar candidaturas. O dono é analista de QA. Responda em português do Brasil. O computador é Windows: use `python`, não `python3`.

Leia o `README.md` para a arquitetura e a instalação.

## Regras que não mudam

- **Este repositório é público.** Nada pessoal entra aqui: nome, currículo, pisos salariais, empresas bloqueadas, e-mail, senhas. Isso vale para testes, exemplos, commits e documentação. Use nomes fictícios.
- **Dados pessoais ficam em `../vagas-qa-privado/`.** `config.json` guarda senhas depois da instalação: não o abra nem mostre o conteúdo. Peça ao dono para editar, ou para informar só o trecho necessário.
- **O robô não acessa o LinkedIn**, nem por navegador ou controle de tela: o contrato de usuário deles proíbe. As vagas de lá vêm dos alertas por e-mail, e o dono envia a candidatura. `fontes.py` bloqueia o domínio, e há teste para isso.
- **Nunca inventar experiência** no currículo ou em formulários. Na falta de informação, perguntar.
- **Bloqueio de empresas e checagem de repetidas** ficam sempre ligados, mesmo no envio automático.
- Senhas, CAPTCHAs, testes técnicos e vídeos são sempre do dono.

## Decisões tomadas

- App em JavaScript puro em `docs/`, porque o GitHub Pages só serve arquivos estáticos. Banco no Supabase, com RLS. Robô em Python 3.11+ só com a biblioteca padrão.
- Só vagas remotas, no Brasil, sem exigência de inglês, Pleno ou Sênior, PJ (preferido) ou CLT.
- O dono aprova o lote diário no início. O envio automático será liberado por canal, após 20 aprovações seguidas sem correção.
- Gupy: os termos não citam automação de candidaturas, mas regras gerais podem alcançá-la. Manter volume baixo.
- As telas Hoje, Vaga e Pipeline já foram aprovadas por ele.

## Estado atual

Pronto: busca (Lever, Greenhouse, Ashby e e-mail), regras, nota, app e esquema do banco. Testado com dados simulados.

Ainda não testado:
- busca com vagas reais;
- leitores de alerta do LinkedIn e da Gupy com e-mails reais (o formato foi presumido);
- projeto Supabase real.

## Próximos passos, em ordem

1. Rodar `python -m unittest` e `python -m robo testar`; calibrar regras e notas com o dono.
2. Cadastrar mais empresas em `portais`. Hoje há só duas.
3. Configurar Supabase, GitHub Pages e alertas de e-mail, conferindo antes do primeiro push que nada pessoal vai junto.
4. Currículo adaptado por vaga, só com fatos do original.
5. Envio automático fora do LinkedIn, com Playwright.
6. Telas de Métricas e Regras.

Rode os testes depois de cada mudança no robô e crie um teste para cada regra nova.
