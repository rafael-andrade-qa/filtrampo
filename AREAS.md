# Áreas e fontes de vagas

Pesquisa de dezembro de 2026. A base em uso é `docs/areas.js`: 18 áreas, com nomes de vaga, buscas, fontes e habilidades. O app e o robô leem o mesmo arquivo.

## O que mais se procura

Não achamos um ranking único e oficial do que os candidatos buscam. Cada fonte mede uma coisa:

| Fonte | O que mede | Resultado |
|---|---|---|
| [BNE](https://blog.bne.com.br/estagiario-e-vendedor-estao-entre-os-profissionais-mais-procurados-em-2026/) | vagas registradas, jan. a nov. de 2026 | estagiário, vendedor, atendente, auxiliar de produção, serviços gerais, auxiliar administrativo |
| [LinkedIn, via Forbes](https://forbes.com.br/carreira/2026/01/empregos-em-alta-para-2026-linkedin-lista-as-profissoes-que-mais-crescem-no-brasil/) | cargos que mais crescem | engenheiro de IA, técnico de enfermagem, planejador financeiro |
| [Quero Home](https://www.querohome.com.br/radar-do-mercado/) | vagas remotas | tecnologia, financeiro e contábil, vendas |
| [Empregos Tec](https://www.empregostec.com.br/radar-do-mercado/) | vagas remotas, out. de 2026 | desenvolvimento, TI |
| [Caged, via Empregando Brasil](https://empregandobrasil.com.br/radar/emprego-formal/2026-10/) | emprego formal, out. de 2026 | logística, produção, atendente de loja |

As áreas saíram do cruzamento disso com o que as fontes abertas têm em português. Trabalho operacional presencial (produção, limpeza, loja) é grande no país, mas quase não aparece nelas: ainda não é bem atendido.

## Onde o robô busca

| Fonte | Áreas | Condições |
|---|---|---|
| Himalayas | todas | link original, crédito, retirar encerradas |
| Sólides | todas; cerca de 70 mil vagas, 1.400 remotas (dez. de 2026) | [conector oficial](https://solides.com.br/lp/mcp-solides-vagas/), aberto e sem login; candidatura no portal deles |
| Greenhouse, Lever e Ashby | todas, pelas empresas de `robo/empresas.py` | API pública |
| InHire | todas, pelas empresas de `INHIRE` em `robo/empresas.py` | página pública de cada empresa; candidatura sem conta |
| Jobicy | as que têm `jobicy` em `areas.js` | link original, crédito, retirar encerradas, no máximo uma leitura por hora |
| Comunidades no GitHub | TI, dados e design (`github` em `areas.js`) | API oficial, até 60 consultas por hora sem login |
| Alertas por e-mail | o que a pessoa configurar | só no computador do dono |

## Sites fortes que ainda não entraram na busca

| Site | Forte em | Caminho conhecido |
|---|---|---|
| LinkedIn | geral | alerta por e-mail, em uso |
| Indeed | geral | alerta por e-mail, já criado; falta escrever o leitor |
| Gupy | geral | alerta por e-mail; leitor escrito, sem teste real |
| InfoJobs | varejo, atendimento, logística, vendas | alerta por e-mail |
| Vagas.com | geral | alerta por e-mail |
| 123Vagas | geral | conector aberto |
| Trampos | design e comunicação | a definir |
| Remotar | remotas | a definir |
| Catho | administrativo e financeiro | a definir |
| GeekHunter e Programathor | TI | a definir |
| Adzuna e Jooble | geral | API com chave gratuita, que depende de cadastro |

Avaliados e deixados de fora por ora: Remotive, RemoteOK (quase tudo só para os EUA), Working Nomads e Get on Board (pouco volume).
