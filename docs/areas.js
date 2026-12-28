// Tudo o que depende da área: nomes de vaga, buscas, fontes e habilidades. O app e o robô (robo/cadastro.py) leem este arquivo.
// Depois de "export default" só pode haver JSON. Para criar uma área, copie uma entrada.
//   diretos: nome mostrado no app -> como aparece no título, sem acento. "~" aceita "de", "em", "para" e o nível no meio.
//   com_contexto: só valem quando a descrição tem algo de "contexto".
//   fora: no título, indica outra área. engano: no título, derruba a vaga se a descrição não tiver nada de "contexto".
//   jobicy e github: onde procurar além dos sites que atendem todas as áreas.
//   pacotes: habilidades comuns a várias áreas.
export default {
"pacotes": {
  "ti": {
    "Git": ["git", "github", "gitlab"], "SQL": ["sql"], "PostgreSQL": ["postgresql", "postgres"], "MySQL": ["mysql", "mariadb"], "SQL Server": ["sql server"], "Oracle": ["oracle", "pl sql", "plsql"],
    "MongoDB": ["mongodb", "mongo"], "Docker": ["docker", "conteineres", "containers"], "Kubernetes": ["kubernetes", "k8s"], "CI/CD": ["ci cd", "integracao continua", "entrega continua"],
    "AWS": ["aws", "amazon web services"], "Azure": ["azure"], "GCP": ["gcp", "google cloud"], "Linux": ["linux"], "Python": ["python"], "Metodologias ágeis": ["scrum", "kanban", "metodologias ageis", "agile"], "Jira": ["jira"],
    "IA generativa": ["ia generativa", "chatgpt", "claude", "copilot", "llm", "llms"]
  },
  "escritorio": {
    "Excel": ["excel", "planilhas", "google sheets"], "Pacote Office": ["pacote office", "microsoft office", "ms office"], "Power BI": ["power bi", "powerbi"], "SAP": ["sap"], "TOTVS": ["totvs", "protheus"],
    "ERP": ["erp"], "Atendimento ao cliente": ["atendimento ao cliente", "atendimento a clientes", "atendimento a cliente"], "Relatórios": ["relatorios", "relatorio gerencial"], "Indicadores": ["indicadores", "kpis", "kpi"],
    "Organização de documentos": ["arquivamento", "controle de documentos", "gestao de documentos", "organizacao de documentos"], "IA no trabalho": ["chatgpt", "inteligencia artificial", "ia generativa", "copilot"]
  }
},
"areas": {
"QA / Testes de software": {
  "nome": "QA de software",
  "diretos": {
    "QA": "qa|quality assurance|quality engineer",
    "Tester": "tester|test engineer",
    "Testador": "testador[a]?",
    "Analista de testes": "analista~(testes?|homologacao)",
    "SDET": "sdet",
    "Engenheiro de testes": "engenheir[oa]~testes?",
    "Automação de testes": "automacao de testes?|testes automatizados",
    "Qualidade de software": "qualidade de software|testes? de software"
  },
  "com_contexto": {
    "Analista de qualidade": "(analista|especialista)~(qualidade|testes?)|quality analyst",
    "Engenheiro de qualidade": "engenheir[oa]~(qualidade|testes?)"
  },
  "contexto": "software|selenium|cypress|playwright|postman|scrum|casos de teste|testes automatizados",
  "engano": "support|suporte|atendimento|customer|call center|contact center|sac",
  "fora": "linguistic",
  "buscas": ["QA", "testes", "tester", "qualidade de software"],
  "jobicy": ["qa-testing"],
  "github": ["qa-brasil/vagas"],
  "habilidades": {
    "Testes de API": ["testes de api", "teste de api", "testes de apis", "api testing", "apis rest", "api rest"],
    "Testes de contrato": ["testes de contrato", "teste de contrato", "contract testing"],
    "Testes E2E": ["e2e", "end to end", "ponta a ponta"],
    "Testes manuais": ["testes manuais", "teste manual", "testes funcionais", "testes exploratorios"],
    "Automação de testes": ["automacao de testes", "testes automatizados", "automacao de teste"],
    "Performance": ["testes de performance", "testes de carga", "teste de carga", "testes de desempenho", "teste de performance", "testes de estresse"],
    "Acessibilidade": ["testes de acessibilidade", "acessibilidade", "wcag"],
    "CI/CD": ["ci cd", "integracao continua", "pipelines", "esteira"],
    "Metodologias ágeis": ["scrum", "kanban", "metodologias ageis", "agile"],
    "IA aplicada a QA": ["inteligencia artificial", "ia generativa", "chatgpt", "claude", "copilot"],
    "Banco de dados": ["sql", "sql server", "mysql", "postgresql", "postgres", "banco de dados", "bancos de dados"],
    "Docker e contêineres": ["docker", "containers", "conteineres"],
    "Cypress": ["cypress"], "Playwright": ["playwright"], "Selenium": ["selenium", "webdriver"], "Appium": ["appium"], "Robot Framework": ["robot framework"],
    "Postman": ["postman"], "RestAssured": ["rest assured", "restassured"], "SoapUI": ["soapui", "soap ui"], "Cucumber": ["cucumber", "bdd", "gherkin"],
    "K6": ["k6"], "JMeter": ["jmeter"], "Gatling": ["gatling"],
    "Jenkins": ["jenkins"], "GitHub Actions": ["github actions"], "Kubernetes": ["kubernetes", "k8s"], "SonarQube": ["sonarqube", "sonar"], "Jira": ["jira"],
    "Python": ["python"], "Java": ["java"], "JavaScript": ["javascript"], "TypeScript": ["typescript"], "Ruby": ["ruby"], "C#": ["c#"],
    "AWS": ["aws", "amazon web services"], "Azure": ["azure", "azure devops"], "GCP": ["gcp", "google cloud"],
    "Certificação ISTQB": ["istqb", "ctfl", "bstqb"]
  }
},
"Desenvolvimento de software": {
  "nome": "desenvolvimento de software",
  "diretos": {
    "Desenvolvedor": "desenvolvimento~(web|mobile|software|sistemas|programacao|java|net|php|python)|desenvolvedora?|pessoas? desenvolvedoras?|developer|dev|devs",
    "Programador": "programadora?|programmer",
    "Engenheiro de software": "engenheir[oa]~software|software engineer|swe|engenharia de software",
    "Back-end": "back end|backend",
    "Front-end": "front end|frontend",
    "Full stack": "full stack|fullstack|full cycle",
    "Mobile": "mobile engineer|engenheir[oa] mobile|react native|flutter",
    "Android": "android",
    "iOS": "ios",
    "Arquiteto de software": "arquitet(o|a|ura)~(software|solucoes|sistemas)|software architect|solutions? architect",
    "Analista desenvolvedor": "analista desenvolvedora?|analista~desenvolvimento|analista programadora?",
    "Líder técnico": "tech lead|lider tecnic[oa]|lideranca tecnica|staff engineer",
    "Product engineer": "product engineer|forward deployed engineer",
    "WordPress": "wordpress",
    "ABAP": "abap",
    "Salesforce": "salesforce developer|desenvolvedora? salesforce",
    "Jogos": "game developer|unity developer|programadora?~jogos",
    "Sistemas embarcados": "embarcados|embedded|firmware",
    "Web3": "blockchain|web3|solidity|smart contracts?"
  },
  "com_contexto": {
    "Analista de sistemas": "analista~sistemas",
    "Consultor técnico": "consultora? tecnic[oa]"
  },
  "contexto": "java|javascript|typescript|python|php|c#|net|node|react|angular|vue|kotlin|swift|golang|ruby|programacao|codigo|desenvolvimento de software|apis",
  "fora": "qa|testes?|tester|negocios|business development|business developer|sales|vendas|curriculum|organizacional|dados|data",
  "buscas": ["desenvolvedor", "engenheiro de software", "programador", "backend", "frontend", "full stack", "mobile"],
  "jobicy": ["engineering", "web-app-design"],
  "github": ["backend-br/vagas", "frontendbr/vagas", "react-brasil/vagas", "dotnetdevbr/vagas", "phpdevbr/vagas", "pydevbr/vagas", "nodejsdevbr/vagas", "androiddevbr/vagas", "CocoaHeadsBrasil/vagas", "flutter-brazil/vagas"],
  "pacotes": ["ti"],
  "habilidades": {
    "JavaScript": ["javascript", "ecmascript"], "TypeScript": ["typescript"], "Java": ["java"], "Kotlin": ["kotlin"], "Swift": ["swift", "swiftui"], "PHP": ["php"], "Ruby": ["ruby", "ruby on rails", "rails"], "Go": ["golang"],
    "C#": ["c#"], ".NET": ["net core", "asp net", "dotnet", "net framework"], "C++": ["c++"], "Rust": ["rust"], "Elixir": ["elixir"], "Delphi": ["delphi"], "COBOL": ["cobol"], "ABAP": ["abap"],
    "React": ["react", "reactjs", "react js"], "React Native": ["react native"], "Next.js": ["next js", "nextjs"], "Angular": ["angular", "angularjs"], "Vue": ["vue", "vuejs", "vue js", "nuxt"], "Node.js": ["node", "nodejs", "node js"], "NestJS": ["nestjs", "nest js"],
    "Spring Boot": ["spring boot", "spring"], "Django": ["django"], "FastAPI": ["fastapi"], "Flask": ["flask"], "Laravel": ["laravel"], "Symfony": ["symfony"], "WordPress": ["wordpress"], "Flutter": ["flutter", "dart"], "Android": ["android", "jetpack compose"], "iOS": ["ios"],
    "HTML e CSS": ["html", "css", "html5", "css3", "sass"], "Tailwind": ["tailwind"], "APIs REST": ["api rest", "apis rest", "restful", "apis restful", "rest api"], "GraphQL": ["graphql"], "gRPC": ["grpc"], "Microsserviços": ["microsservicos", "microservicos", "microservices"],
    "Kafka": ["kafka"], "RabbitMQ": ["rabbitmq"], "Redis": ["redis"], "Elasticsearch": ["elasticsearch", "elastic"], "Terraform": ["terraform"], "Testes automatizados": ["testes automatizados", "testes unitarios", "tdd", "jest", "junit"],
    "Clean Code e SOLID": ["clean code", "solid", "clean architecture", "arquitetura limpa"], "DDD": ["ddd", "domain driven design"], "Design patterns": ["design patterns", "padroes de projeto"], "Salesforce": ["salesforce", "apex"], "Unity": ["unity"]
  }
},
"Dados e inteligência artificial": {
  "nome": "dados e IA",
  "diretos": {
    "Analista de dados": "analista~dados|data analyst|(analista|especialista)~analytics|(product )?analytics (analyst|specialist)|data visualization",
    "Cientista de dados": "cientista~dados|data scientist|ciencia de dados",
    "Engenheiro de dados": "engenheir[oa]~dados|data engineer|engenharia~(plataforma~)?dados",
    "Analytics engineer": "analytics engineer|engenheir[oa]~analytics",
    "Analista de BI": "analista~(bi|power bi|business intelligence)|business intelligence|bi analyst|desenvolvedora?~(bi|power bi)",
    "Engenheiro de IA": "(engenheir[oa]|engenharia)~(ia|ai|inteligencia artificial)|ai (application )?engineer|especialista~(ia|inteligencia artificial)|desenvolvedora?~(ia|inteligencia artificial)",
    "Machine learning": "machine learning|ml engineer|mlops|aprendizado de maquina",
    "Arquiteto de dados": "arquitet[oa]~dados|data architect",
    "Administrador de banco de dados": "dba|(administradora?|analista|especialista)~bancos?~dados|database administrator",
    "Governança de dados": "governanca de dados|data governance|qualidade de dados|data steward",
    "Assistente de dados": "(assistente|auxiliar|tecnic[oa])~dados",
    "Estatístico": "estatistic[oa]|statistician",
    "Analista quantitativo": "analista quantitativ[oa]|quant",
    "Anotador de dados": "anotadora?~dados|data annotat[a-z]*|ai trainer|treinadora?~ia"
  },
  "com_contexto": {
    "Analista de inteligência": "analista~inteligencia",
    "Analista de informações": "analista~informacoes"
  },
  "contexto": "sql|python|power bi|tableau|looker|dados|dashboards?|machine learning|etl",
  "fora": "protecao de dados|entrada de dados|privacidade|data center|datacenter|qa|testes?",
  "buscas": ["analista de dados", "engenheiro de dados", "cientista de dados", "business intelligence", "inteligência artificial", "machine learning"],
  "jobicy": ["data-science"],
  "github": ["datascience-br/vagas"],
  "pacotes": ["ti"],
  "habilidades": {
    "Power BI": ["power bi", "powerbi", "dax"], "Tableau": ["tableau"], "Looker": ["looker", "looker studio", "data studio"], "Qlik": ["qlik", "qlikview", "qlik sense"], "Metabase": ["metabase"], "Excel": ["excel", "planilhas", "google sheets"],
    "R": ["linguagem r", "rstudio"], "Pandas": ["pandas", "numpy"], "scikit-learn": ["scikit learn", "sklearn"], "TensorFlow": ["tensorflow", "keras"], "PyTorch": ["pytorch"], "Spark": ["spark", "pyspark"], "Databricks": ["databricks"], "Airflow": ["airflow"], "dbt": ["dbt"],
    "Snowflake": ["snowflake"], "BigQuery": ["bigquery", "big query"], "Redshift": ["redshift"], "Kafka": ["kafka"], "Hadoop": ["hadoop", "hive"], "ETL": ["etl", "elt", "pipelines de dados", "pipeline de dados"], "Modelagem de dados": ["modelagem de dados", "modelagem dimensional", "data warehouse", "data lake", "lakehouse"],
    "Machine learning": ["machine learning", "aprendizado de maquina"], "MLOps": ["mlops", "mlflow"], "NLP": ["nlp", "processamento de linguagem natural"], "Visão computacional": ["visao computacional", "computer vision"], "RAG e agentes": ["rag", "langchain", "langgraph", "agentes de ia", "ai agents"],
    "Estatística": ["estatistica", "teste ab", "testes ab", "a b test"], "Governança de dados": ["governanca de dados", "data governance"], "Scala": ["scala"], "SAS": ["sas"], "Google Analytics": ["google analytics", "ga4"]
  }
},
"Infraestrutura, nuvem e segurança": {
  "nome": "infraestrutura, nuvem e segurança",
  "diretos": {
    "DevOps": "devops|devsecops",
    "SRE": "sre|site reliability|reliability engineer",
    "Engenheiro de plataforma": "platform engineer|engenheir[oa]~plataforma",
    "Nuvem": "cloud engineer|cloud|engenheir[oa]~nuvem|(analista|arquitet[oa]|especialista)~nuvem",
    "Analista de infraestrutura": "(analista|engenheir[oa]|especialista|assistente|tecnic[oa])~(infraestrutura|infra)|infrastructure engineer",
    "Analista de redes": "(analista|engenheir[oa]|administradora?|tecnic[oa]|especialista)~redes|network engineer",
    "Administrador de sistemas": "administradora?~(sistemas|servidores)|sysadmin|systems? administrator",
    "Segurança da informação": "seguranca da informacao|information security|infosec|security engineer|security analyst",
    "Cibersegurança": "ciberseguranca|cyberseguranca|cyber ?security|cyber",
    "Analista de SOC": "soc|resposta a incidentes|incident response|threat intelligence",
    "Pentester": "pentester|pentest|red team|offensive security|ethical hacker",
    "Gestão de acessos": "gestao de (acessos|identidades?)|iam|pam",
    "Analista de NOC": "noc",
    "Privacidade de dados": "protecao de dados|privacidade de dados|dpo|lgpd",
    "Observabilidade": "observabilidade|observability"
  },
  "com_contexto": {
    "Analista de segurança": "(analista|especialista|engenheir[oa]|consultora?)~seguranca",
    "Analista de operações de TI": "analista~(operacoes|producao)"
  },
  "contexto": "linux|firewall|cloud|nuvem|aws|azure|siem|iso 27001|servidores|kubernetes|vmware|ciberseguranca|seguranca da informacao",
  "fora": "seguranca do trabalho|sst|patrimonial|vendas|sales|account|executiv[oa]|civil|marketing",
  "buscas": ["devops", "infraestrutura", "segurança da informação", "cloud", "redes", "SRE"],
  "jobicy": ["admin", "cybersecurity"],
  "pacotes": ["ti"],
  "habilidades": {
    "Terraform": ["terraform"], "Ansible": ["ansible"], "Jenkins": ["jenkins"], "GitHub Actions": ["github actions"], "GitLab CI": ["gitlab ci"], "Azure DevOps": ["azure devops"], "ArgoCD": ["argocd", "argo cd", "gitops"], "Helm": ["helm"], "OpenShift": ["openshift"],
    "Prometheus": ["prometheus"], "Grafana": ["grafana"], "Datadog": ["datadog"], "Zabbix": ["zabbix"], "New Relic": ["new relic"], "Elastic Stack": ["elk", "elasticsearch", "kibana"], "Windows Server": ["windows server"], "Active Directory": ["active directory", "entra id"], "VMware": ["vmware", "vsphere"], "Hyper-V": ["hyper v"],
    "Shell Script": ["shell script", "bash"], "PowerShell": ["powershell"], "Redes TCP/IP": ["tcp ip", "vlan", "vpn", "dns"], "Cisco": ["cisco", "ccna"], "Firewall": ["firewall", "firewalls", "fortinet", "fortigate", "palo alto"], "ITIL": ["itil"], "Backup": ["backup", "veeam", "disaster recovery"],
    "SIEM": ["siem", "splunk", "sentinel", "qradar"], "EDR": ["edr", "xdr", "crowdstrike"], "ISO 27001": ["iso 27001"], "LGPD": ["lgpd"], "OWASP": ["owasp"], "Pentest": ["pentest", "teste de invasao"], "Gestão de vulnerabilidades": ["gestao de vulnerabilidades", "vulnerabilidades", "nessus", "qualys"], "IAM": ["iam", "gestao de identidades", "gestao de acessos"], "Resposta a incidentes": ["resposta a incidentes"]
  }
},
"Suporte técnico de TI": {
  "nome": "suporte técnico",
  "diretos": {
    "Analista de suporte": "(analista|assistente|auxiliar|tecnic[oa]|agente|especialista|consultora?)~suporte|support (analyst|engineer|specialist)",
    "Suporte técnico": "suporte tecnic[oa]|technical support|tech support|suporte~(ti|sistemas?|software)",
    "Help desk": "help ?desk",
    "Service desk": "service ?desk",
    "Técnico de informática": "tecnic[oa]~(informatica|ti|tecnologia)",
    "Analista de TI": "(analista|assistente|auxiliar)~(ti|tecnologia da informacao|informatica)",
    "Suporte N1, N2 e N3": "suporte n[1-3]|n[1-3] suporte|suporte nivel [1-3]",
    "Suporte de campo": "field service|suporte de campo|field support",
    "Implantação de sistemas": "(analista|consultora?|tecnic[oa]|especialista)~(implantacao|implementacao)",
    "Analista de sustentação": "sustentacao|application support",
    "Analista de ERP": "(analista|consultora?)~(erp|totvs|protheus|sankhya)"
  },
  "com_contexto": {
    "Suporte ao cliente de software": "suporte~clientes?|customer support",
    "Analista de sistemas": "analista~sistemas"
  },
  "contexto": "windows|help desk|service desk|chamados|tickets|hardware|software|sistemas?|informatica|erp",
  "fora": "vendas|marketing|sales|juridic[oa]|enfermagem",
  "buscas": ["suporte técnico", "analista de suporte", "help desk", "service desk", "implantação"],
  "jobicy": ["technical-support"],
  "pacotes": ["escritorio"],
  "habilidades": {
    "Windows": ["windows", "windows 10", "windows 11"], "Windows Server": ["windows server"], "Active Directory": ["active directory"], "Linux": ["linux"], "Microsoft 365": ["office 365", "microsoft 365", "m365", "exchange"], "Google Workspace": ["google workspace", "g suite"], "Redes": ["redes", "tcp ip", "vpn", "dns"],
    "Hardware": ["hardware", "manutencao de computadores", "montagem e manutencao"], "Acesso remoto": ["acesso remoto", "anydesk", "teamviewer"], "Zendesk": ["zendesk"], "Jira": ["jira", "jira service management"], "Freshdesk": ["freshdesk", "freshservice"], "GLPI": ["glpi"], "ServiceNow": ["servicenow"], "Movidesk": ["movidesk"],
    "ITIL": ["itil"], "SLA": ["sla", "slas"], "SQL": ["sql"], "Abertura de chamados": ["chamados", "tickets"], "Base de conhecimento": ["base de conhecimento"], "Treinamento de usuários": ["treinamento de usuarios", "treinamentos"], "Implantação": ["implantacao", "onboarding"], "APIs": ["api", "apis"]
  }
},
"Produto e projetos": {
  "nome": "produto e projetos",
  "diretos": {
    "Product manager": "product manager|pm|gerente~produtos?|gpm|product lead",
    "Product owner": "product owner|po|dona? do produto",
    "Analista de produto": "(analista|assistente|especialista)~produtos?|product analyst|associate product manager|apm",
    "Product ops": "product ops|product operations",
    "Gerente de projetos": "gerente~projetos?|project manager|gestora?~projetos?|pmo",
    "Analista de projetos": "(analista|assistente|auxiliar|especialista)~projetos?|project analyst|project coordinator",
    "Scrum master": "scrum master",
    "Agilista": "agilista|agile (coach|master)|delivery manager",
    "Analista de negócios": "business analyst|analista~requisitos",
    "Program manager": "program manager|gerente~programas?",
    "Analista de processos": "analista~processos|bpm|melhoria continua"
  },
  "com_contexto": { "Analista de negócios de TI": "analista~negocios" },
  "contexto": "requisitos|backlog|scrum|stakeholders|sistemas?|software|roadmap|historias de usuario",
  "fora": "marketing|obras?|civil|eletric[oa]|mecanic[oa]|design|juridic[oa]|vendas|sales|estrutural|arquitetura|interiores",
  "buscas": ["product manager", "product owner", "analista de projetos", "gerente de projetos", "scrum master", "analista de processos"],
  "jobicy": ["project-management", "management"],
  "pacotes": ["escritorio"],
  "habilidades": {
    "Scrum": ["scrum"], "Kanban": ["kanban"], "Metodologias ágeis": ["metodologias ageis", "agile", "agilidade"], "Jira": ["jira", "confluence"], "Backlog": ["backlog", "priorizacao"], "Roadmap": ["roadmap"], "Discovery": ["discovery", "product discovery"], "Histórias de usuário": ["historias de usuario", "user stories"],
    "OKRs": ["okr", "okrs"], "Métricas de produto": ["metricas de produto", "amplitude", "mixpanel", "google analytics"], "Testes A/B": ["teste ab", "testes ab", "teste a b", "testes a b"], "Figma": ["figma"], "SQL": ["sql"], "PMBOK": ["pmbok"], "Certificação PMP": ["pmp", "capm"], "Certificação Scrum": ["psm", "pspo", "csm", "cspo"],
    "MS Project": ["ms project", "microsoft project"], "Gestão de riscos": ["gestao de riscos"], "Cronograma": ["cronograma", "cronogramas"], "Stakeholders": ["stakeholders", "partes interessadas"], "Mapeamento de processos": ["mapeamento de processos", "bpmn", "bpm", "bizagi"], "Lean Six Sigma": ["lean", "six sigma"], "Requisitos": ["levantamento de requisitos", "analise de requisitos"], "Trello, Asana ou Monday": ["trello", "asana", "monday", "clickup", "notion"]
  }
},
"Design e UX": {
  "nome": "design",
  "diretos": {
    "Designer": "designer|design",
    "UX designer": "ux|user experience|experiencia do usuario",
    "UI designer": "ui",
    "Product designer": "product designer|designer~produto",
    "Designer gráfico": "designer~grafic[oa]|graphic designer|arte ?finalista",
    "UX writer": "ux writer|ux writing|content designer",
    "UX researcher": "ux research[a-z]*|user research[a-z]*|pesquisadora?~(ux|usuarios?)",
    "Web designer": "web ?designer",
    "Motion designer": "motion|animadora?",
    "Editor de vídeo": "editora?~videos?|video editor|videomaker|filmmaker",
    "Diretor de arte": "diretora?~arte|art director|direcao de arte",
    "Ilustrador": "ilustradora?|illustrator",
    "Design system": "design system|design ops",
    "Fotógrafo": "fotograf[oa]"
  },
  "fora": "curriculum|instrucional|instructional|learning|chip|hardware|circuit|interiores|moveis",
  "buscas": ["designer", "UX", "product designer", "motion designer", "editor de vídeo"],
  "jobicy": ["design-multimedia"],
  "github": ["remotejobsbr/design-ux-vagas"],
  "habilidades": {
    "Figma": ["figma"], "Photoshop": ["photoshop"], "Illustrator": ["illustrator"], "InDesign": ["indesign"], "After Effects": ["after effects"], "Premiere": ["premiere"], "DaVinci Resolve": ["davinci"], "CapCut": ["capcut"], "Canva": ["canva"], "CorelDRAW": ["corel", "coreldraw"], "Adobe XD": ["adobe xd"], "Blender": ["blender", "cinema 4d"],
    "Pesquisa com usuários": ["pesquisa com usuarios", "pesquisas com usuarios", "user research", "ux research"], "Testes de usabilidade": ["teste de usabilidade", "testes de usabilidade"], "Prototipação": ["prototipacao", "prototipos", "prototipagem"], "Wireframes": ["wireframe", "wireframes"], "Design system": ["design system", "design systems"], "Jornada do usuário": ["jornada do usuario", "jornada do cliente", "personas"], "Arquitetura da informação": ["arquitetura da informacao"],
    "Acessibilidade": ["acessibilidade", "wcag"], "UX writing": ["ux writing", "microcopy"], "Identidade visual": ["identidade visual", "branding"], "Tipografia": ["tipografia"], "Social media": ["social media", "redes sociais"], "HTML e CSS": ["html", "css"], "Webflow": ["webflow", "framer"], "WordPress": ["wordpress", "elementor"], "Motion": ["motion", "animacao"], "IA para design": ["midjourney", "firefly", "ia generativa", "inteligencia artificial"]
  }
},
"Marketing e conteúdo": {
  "nome": "marketing e conteúdo",
  "diretos": {
    "Marketing": "marketing",
    "Social media": "social media|redes sociais|midias sociais",
    "Tráfego pago": "trafego|midia paga|media buyer|paid media|performance media|google ads|midia~performance|analista~midia",
    "SEO": "seo",
    "Redator": "redatora?|copywriter|copy writer|redacao",
    "Produtor de conteúdo": "conteudo|conteudista|content (creator|writer|manager|specialist)",
    "Growth": "growth",
    "CRM e e-mail marketing": "(analista|assistente|especialista)~crm|email marketing|e mail marketing|lifecycle",
    "Inbound e geração de leads": "inbound marketing|geracao~leads|demand generation|geracao de demanda",
    "Branding": "branding|marca|brand",
    "Comunicação": "(analista|assistente|auxiliar|especialista)~comunicacao|comunicacao interna|comunicacao corporativa",
    "Assessoria de imprensa": "assessora?~imprensa|relacoes publicas|public relations",
    "Jornalista": "jornalista|reporter|editora?~(texto|conteudo)",
    "Revisor e tradutor": "revisora?|tradutora?|translator|legendadora?",
    "Community manager": "community manager|gestora?~comunidades?|gerente~comunidades?",
    "E-commerce": "(analista|assistente|auxiliar|especialista|gerente)~(e commerce|ecommerce|marketplaces?|mktplace)",
    "Influenciadores": "influenciadores|influencer|creators",
    "Eventos": "(analista|assistente|produtora?)~eventos",
    "Trade marketing": "trade"
  },
  "fora": "desenvolvedora?|developer|engenheir[oa]|vendas|vendedora?|contabil|fiscal|telemarketing|trade finance|judicial|contratos|advogad[oa]",
  "buscas": ["marketing", "social media", "tráfego", "SEO", "redator", "conteúdo", "growth", "comunicação"],
  "jobicy": ["marketing", "copywriting", "seo"],
  "habilidades": {
    "Google Ads": ["google ads", "adwords"], "Meta Ads": ["meta ads", "facebook ads", "instagram ads"], "TikTok Ads": ["tiktok ads"], "LinkedIn Ads": ["linkedin ads"], "Google Analytics": ["google analytics", "ga4"], "Google Tag Manager": ["tag manager", "gtm"], "SEO": ["seo"], "SEMrush ou Ahrefs": ["semrush", "ahrefs"], "Search Console": ["search console"],
    "RD Station": ["rd station"], "HubSpot": ["hubspot"], "Salesforce Marketing Cloud": ["marketing cloud"], "E-mail marketing": ["email marketing", "e mail marketing", "mailchimp"], "Automação de marketing": ["automacao de marketing"], "CRM": ["crm"], "Inbound marketing": ["inbound"], "Copywriting": ["copywriting", "copy"], "Redação": ["redacao", "producao de textos", "redacao publicitaria"], "Marketing de conteúdo": ["marketing de conteudo", "producao de conteudo"],
    "Gestão de redes sociais": ["redes sociais", "social media", "midias sociais"], "Canva": ["canva"], "Photoshop": ["photoshop"], "Figma": ["figma"], "Edição de vídeo": ["edicao de video", "edicao de videos", "capcut", "premiere"], "WordPress": ["wordpress"], "Branding": ["branding"], "Planejamento de campanhas": ["campanhas", "planejamento de campanha"], "Métricas e funil": ["funil", "cac", "roi", "roas"],
    "Testes A/B": ["teste ab", "testes ab", "teste a b", "testes a b"], "Marketplaces": ["marketplace", "marketplaces", "mercado livre"], "Shopify ou VTEX": ["shopify", "vtex", "nuvemshop"], "Eventos": ["eventos"], "Assessoria de imprensa": ["assessoria de imprensa", "imprensa"], "Power BI ou Looker Studio": ["power bi", "looker studio", "data studio"], "Excel": ["excel", "planilhas"], "IA para conteúdo": ["chatgpt", "ia generativa", "inteligencia artificial"]
  }
},
"Vendas e comercial": {
  "nome": "vendas",
  "diretos": {
    "Vendedor": "vendedora?|sales representative|sales executive",
    "Vendas": "vendas|sales",
    "SDR": "sdr|sales development|pre vendas|pre vendedora?|presales",
    "BDR": "bdr|business development|desenvolvimento de negocios",
    "Closer": "closer",
    "Executivo de vendas": "executiv[oa]~(vendas|contas|negocios|comercial)|account executive",
    "Executivo comercial": "executiv[oa] comercial",
    "Inside sales": "inside sales",
    "Consultor comercial": "consultora?~(comercial|vendas|negocios)",
    "Representante comercial": "representante~(comercial|vendas)",
    "Assistente comercial": "(assistente|auxiliar|analista|agente|especialista)~(comercial|vendas)",
    "Gerente de contas": "gerente~(contas?|relacionamento|negocios)|account manager|key account|kam|especialista~gestao~contas",
    "Televendas": "televendas|operadora?~(televendas|vendas)",
    "Promotor de vendas": "promotora?",
    "Farmer e hunter": "farmer|hunter",
    "Parcerias": "(analista|executiv[oa]|gerente|especialista)~parcerias|partnerships?|partner manager|canais",
    "Sales ops": "sales ops|sales operations|revenue operations|revops|inteligencia comercial",
    "Corretor": "corretora?",
    "Atendente de loja": "atendente~(loja|vendas)|balconista|operadora?~caixa"
  },
  "fora": "desenvolvedora?|developer|juridic[oa]|contabil|fiscal|salesforce|recrutamento",
  "buscas": ["vendas", "vendedor", "SDR", "executivo de vendas", "comercial", "closer", "account"],
  "jobicy": ["seller"],
  "pacotes": ["escritorio"],
  "habilidades": {
    "Prospecção": ["prospeccao", "prospectar", "outbound"], "Negociação": ["negociacao"], "Pré-vendas": ["pre vendas", "qualificacao de leads"], "Fechamento": ["fechamento de vendas", "fechamento"], "Vendas B2B": ["b2b"], "Vendas B2C": ["b2c", "varejo"], "Vendas consultivas": ["venda consultiva", "vendas consultivas"], "Inside sales": ["inside sales"], "Funil de vendas": ["funil de vendas", "pipeline de vendas", "funil"],
    "CRM": ["crm"], "Salesforce": ["salesforce"], "HubSpot": ["hubspot"], "Pipedrive": ["pipedrive"], "RD Station": ["rd station"], "SPIN Selling e BANT": ["spin selling", "bant", "spin"], "Cold call": ["cold call", "cold calls", "ligacoes"], "LinkedIn Sales Navigator": ["sales navigator"], "Gestão de carteira": ["carteira de clientes", "gestao de carteira"], "Pós-venda": ["pos venda", "pos vendas"],
    "Metas": ["metas", "batimento de metas", "quota"], "Propostas comerciais": ["propostas comerciais", "elaboracao de propostas"], "Vendas de SaaS": ["saas"], "WhatsApp": ["whatsapp"], "Televendas": ["televendas", "telemarketing"], "Demonstração de produto": ["demonstracoes", "demonstracao de produto", "demo"], "Parcerias": ["parcerias"]
  }
},
"Atendimento e sucesso do cliente": {
  "nome": "atendimento",
  "diretos": {
    "Atendente": "atendentes?",
    "Atendimento ao cliente": "atendimento",
    "SAC": "sac",
    "Customer success": "customer success|sucesso do cliente|csm|cs",
    "Customer experience": "customer experience|experiencia do cliente|cx",
    "Suporte ao cliente": "suporte~clientes?|customer (support|service|care)",
    "Operador de telemarketing": "telemarketing|teleatendimento|call center|contact center|teleoperadora?",
    "Relacionamento com o cliente": "(analista|assistente|auxiliar|consultora?|agente|especialista)~relacionamento",
    "Onboarding": "onboarding~clientes?|analista~onboarding|customer onboarding|especialista~onboarding",
    "Pós-venda": "pos vendas?",
    "Recepcionista": "recepcionistas?",
    "Ouvidoria": "ouvidoria",
    "Cobrança por telefone": "(operadora?|negociadora?|atendente)~cobranca",
    "Monitor de qualidade": "monitora?~qualidade",
    "Backoffice de atendimento": "back ?office|back office",
    "Moderador": "moderadora?|content moderator|moderacao"
  },
  "fora": "desenvolvedora?|developer|engenheir[oa]|juridic[oa]|medic[oa]|farmacia|enfermagem|marketing",
  "buscas": ["atendimento", "customer success", "atendente", "SAC", "suporte ao cliente", "relacionamento"],
  "jobicy": ["supporting"],
  "pacotes": ["escritorio"],
  "habilidades": {
    "Zendesk": ["zendesk"], "Intercom": ["intercom"], "Freshdesk": ["freshdesk"], "Movidesk": ["movidesk"], "Blip": ["blip", "take blip"], "CRM": ["crm"], "Salesforce": ["salesforce"], "HubSpot": ["hubspot"], "WhatsApp": ["whatsapp"], "Chat": ["chat", "chats"], "Atendimento por telefone": ["atendimento telefonico", "telefone", "ligacoes", "ura"], "Atendimento por e-mail": ["atendimento por e mail", "atendimento por email"],
    "Reclame Aqui": ["reclame aqui"], "Redes sociais": ["redes sociais"], "NPS e CSAT": ["nps", "csat"], "Churn e retenção": ["churn", "retencao"], "Onboarding": ["onboarding", "implantacao"], "Upsell": ["upsell", "cross sell", "expansao de carteira"], "Gestão de carteira": ["carteira de clientes", "gestao de carteira"], "Health score": ["health score"], "SLA": ["sla", "slas"],
    "Resolução de conflitos": ["resolucao de conflitos", "resolucao de problemas"], "Boa escrita": ["boa escrita", "boa comunicacao escrita", "comunicacao escrita"], "Cobrança": ["cobranca", "negociacao de dividas"], "Treinamento de clientes": ["treinamento de clientes", "treinamentos"], "Digitação": ["digitacao"], "Experiência com SaaS": ["saas"]
  }
},
"Administrativo": {
  "nome": "administrativo",
  "diretos": {
    "Assistente administrativo": "(assistente|auxiliar|analista|tecnic[oa]|agente|apoio)~administrativ[oa]|administrative assistant",
    "Assistente executivo": "(assistente|secretari[oa]) executiv[oa]|executive assistant",
    "Secretário": "secretari[oa]",
    "Assistente virtual": "assistente virtual|virtual assistant",
    "Auxiliar de escritório": "(auxiliar|assistente)~escritorio|office (assistant|manager)",
    "Digitador": "digitadora?|data entry|entrada de dados",
    "Backoffice": "back ?office|back office",
    "Analista de operações": "(analista|assistente|auxiliar)~operacoes|operations (analyst|associate|assistant)",
    "Assistente de cadastro": "(analista|assistente|auxiliar)~cadastros?",
    "Analista de contratos": "(analista|assistente|auxiliar)~contratos",
    "Facilities": "facilities|servicos gerais",
    "Jovem aprendiz": "jovem aprendiz|aprendiz",
    "Assistente de licitação": "(analista|assistente|auxiliar)~licitac(ao|oes)",
    "Arquivista": "arquivista|documentacao"
  },
  "com_contexto": { "Assistente": "assistente|auxiliar" },
  "contexto": "rotinas administrativas|apoio administrativo|suporte administrativo|area administrativa|atividades administrativas",
  "fora": "engenheir[oa]|juridic[oa]|contabil|fiscal|vendas|enfermagem|banco de dados|producao|cozinha",
  "buscas": ["administrativo", "assistente administrativo", "secretária", "assistente virtual", "backoffice", "operações", "jovem aprendiz"],
  "jobicy": ["admin-support", "business"],
  "pacotes": ["escritorio"],
  "habilidades": {
    "Word": ["word"], "Google Workspace": ["google workspace", "google drive", "google docs"], "Agenda": ["gestao de agenda", "gestao de agendas", "agendamento", "agendamentos", "controle de agenda"], "Viagens": ["viagens", "reservas de viagem"], "Emissão de notas": ["notas fiscais", "emissao de notas", "nota fiscal"], "Contas a pagar e receber": ["contas a pagar", "contas a receber"], "Contratos": ["contratos", "gestao de contratos"],
    "Cadastro": ["cadastro", "cadastros"], "Digitação": ["digitacao"], "Compras": ["compras", "cotacao", "cotacoes"], "Controle de estoque": ["estoque"], "Atas e reuniões": ["atas", "reunioes"], "Licitações": ["licitacao", "licitacoes", "pregao"], "Rotinas administrativas": ["rotinas administrativas"], "Atendimento telefônico": ["atendimento telefonico"], "Notion, Trello ou Asana": ["notion", "trello", "asana", "monday", "clickup"], "Redação": ["redacao", "boa escrita"]
  }
},
"Financeiro e contabilidade": {
  "nome": "finanças e contabilidade",
  "diretos": {
    "Analista financeiro": "(analista|assistente|auxiliar|tecnic[oa]|consultora?|especialista)~(financeir[oa]|financas)|financial analyst|finance (analyst|associate|specialist)",
    "Contador": "contadora?|accountant",
    "Analista contábil": "(analista|assistente|auxiliar|tecnic[oa]|especialista)~(contabil|contabilidade)|accounting",
    "Analista fiscal": "(analista|assistente|auxiliar|especialista|consultora?)~(fiscal|tributari[oa]|impostos)|tax (analyst|specialist)",
    "Contas a pagar": "contas~pagar|accounts payable",
    "Contas a receber": "contas~receber|accounts receivable",
    "Faturamento": "faturamento|faturista|billing",
    "Controladoria": "controladoria|controller|fp a|fpa|planejamento financeiro",
    "Orçamento": "(analista|assistente)~(orcamentos?|custos)",
    "Tesouraria": "tesouraria|tesoureir[oa]|treasury",
    "Auditoria": "auditora?|auditoria|internal audit|controles internos",
    "Crédito e cobrança": "(analista|assistente|auxiliar)~(credito|cobranca|politicas~(credito|cobranca))|credit analyst",
    "Risco e fraude": "(analista|especialista)~(riscos?|fraudes?|prevencao)|risk analyst|fraud",
    "Compliance": "compliance|pld|kyc|aml",
    "Consultor de investimentos": "(consultora?|consultoria|assessora?|assessoria|analista|especialista)~investimentos",
    "Planejador financeiro": "planejadora? financeir[oa]",
    "BPO financeiro": "bpo",
    "Conciliação": "conciliacao",
    "Atuário": "atuari[oa]|actuar[a-z]*",
    "Analista de seguros": "(analista|assistente|auxiliar)~(seguros|sinistros)"
  },
  "fora": "desenvolvedora?|developer|engenheir[oa]|vendas|marketing|qualidade|obras?|enfermagem|juridic[oa]|auditora? de qualidade",
  "buscas": ["financeiro", "contábil", "fiscal", "contador", "controladoria", "contas a pagar", "auditoria", "compliance", "crédito"],
  "jobicy": ["accounting-finance"],
  "pacotes": ["escritorio"],
  "habilidades": {
    "Contas a pagar": ["contas a pagar"], "Contas a receber": ["contas a receber"], "Conciliação bancária": ["conciliacao bancaria", "conciliacoes bancarias", "conciliacao", "conciliacoes"], "Fluxo de caixa": ["fluxo de caixa"], "Faturamento": ["faturamento"], "DRE e balanço": ["dre", "balanco patrimonial", "demonstracoes financeiras", "demonstracoes contabeis"], "Fechamento contábil": ["fechamento contabil", "fechamento mensal"], "Orçamento": ["orcamento", "budget", "forecast"],
    "IFRS e CPC": ["ifrs", "cpc", "us gaap"], "Apuração de impostos": ["apuracao de impostos", "icms", "pis", "cofins", "irpj"], "SPED": ["sped", "ecd", "ecf", "efd"], "Simples e Lucro Presumido": ["simples nacional", "lucro presumido", "lucro real"], "Reforma tributária": ["reforma tributaria", "ibs", "cbs"], "Domínio Sistemas": ["dominio sistemas", "sistema dominio"], "Omie ou Conta Azul": ["omie", "conta azul"], "Oracle ERP": ["oracle", "netsuite"],
    "CRC": ["crc"], "CPA e CEA": ["cpa 10", "cpa 20", "cea", "anbima", "cfp"], "Análise de crédito": ["analise de credito"], "Cobrança": ["cobranca"], "Auditoria": ["auditoria", "sox"], "Prevenção à fraude": ["prevencao a fraude", "prevencao a fraudes", "antifraude"], "PLD e KYC": ["pld", "kyc", "lavagem de dinheiro"], "Modelagem financeira": ["modelagem financeira", "valuation"], "SQL": ["sql"], "Excel avançado": ["excel avancado", "vba", "macros"]
  }
},
"Recursos humanos": {
  "nome": "recursos humanos",
  "diretos": {
    "RH": "rh|recursos humanos|human resources|hr",
    "Recrutador": "recrutadora?|recruiter|recrutamento",
    "Tech recruiter": "tech recruiter|technical recruiter|talent acquisition|aquisicao de talentos",
    "Departamento pessoal": "departamento pessoal|dp|folha de pagamento|folha|payroll",
    "Business partner": "business partner|hrbp|bp",
    "Gente e gestão": "gente|people|pessoas e cultura|gestao de pessoas",
    "Treinamento e desenvolvimento": "treinamento e desenvolvimento|treinamento|t d|desenvolvimento humano|educacao corporativa",
    "Remuneração e benefícios": "remuneracao|beneficios|compensation",
    "Employer branding": "employer branding|marca empregadora",
    "Cultura e clima": "cultura e clima|clima organizacional|engajamento",
    "Diversidade": "diversidade|inclusao",
    "Desenvolvimento organizacional": "desenvolvimento organizacional|psicolog[oa] organizacional",
    "Headhunter": "headhunter|hunting"
  },
  "fora": "desenvolvedora?|developer|engenheir[oa]|vendas|cientista|dados|finance business partner|professora?|treinamento comercial",
  "buscas": ["recursos humanos", "RH", "recrutamento", "recrutador", "departamento pessoal", "folha de pagamento", "business partner"],
  "jobicy": ["hr"],
  "pacotes": ["escritorio"],
  "habilidades": {
    "Recrutamento e seleção": ["recrutamento e selecao", "recrutamento", "selecao"], "Hunting": ["hunting", "sourcing", "busca ativa"], "Gupy": ["gupy"], "LinkedIn Recruiter": ["linkedin recruiter"], "Entrevistas por competência": ["entrevista por competencia", "entrevistas por competencia", "entrevistas"], "Recrutamento de tecnologia": ["tech recruiter", "vagas de tecnologia", "recrutamento tech"], "Folha de pagamento": ["folha de pagamento"], "eSocial": ["esocial", "e social"], "Admissão e rescisão": ["admissao", "admissoes", "rescisao", "rescisoes"],
    "Ponto e férias": ["ponto eletronico", "controle de ponto", "ferias"], "Legislação trabalhista": ["legislacao trabalhista", "clt"], "Benefícios": ["beneficios"], "Cargos e salários": ["cargos e salarios", "remuneracao"], "Treinamento": ["treinamento", "treinamentos", "t d"], "Avaliação de desempenho": ["avaliacao de desempenho"], "Onboarding": ["onboarding", "integracao de novos colaboradores"], "Clima e cultura": ["clima organizacional", "pesquisa de clima", "cultura organizacional"], "People analytics": ["people analytics"],
    "Diversidade e inclusão": ["diversidade", "inclusao"], "Employer branding": ["employer branding", "marca empregadora"], "ADP ou Senior": ["adp", "senior sistemas", "rm labore"], "Testes comportamentais": ["disc", "testes comportamentais"]
  }
},
"Jurídico": {
  "nome": "área jurídica",
  "diretos": {
    "Advogado": "advogad[oa]s?|lawyer|attorney|legal counsel",
    "Analista jurídico": "(analista|assistente|auxiliar|tecnic[oa]|coordenadora?)~juridic[oa]|legal (analyst|assistant|specialist)",
    "Jurídico": "juridic[oa]",
    "Paralegal": "paralegal",
    "Direito": "direito",
    "Contencioso": "contencioso",
    "Contratos": "(analista|assistente|advogad[oa]|especialista)~contratos",
    "Legal ops": "legal ops|legal operations|controladoria juridica",
    "Societário": "societari[oa]",
    "Propriedade intelectual": "propriedade intelectual|marcas e patentes",
    "Assuntos regulatórios": "assuntos regulatorios|regulatorio|regulatory affairs",
    "Correspondente jurídico": "correspondente"
  },
  "fora": "desenvolvedora?|developer|vendas|marketing|professora?|bancari[oa]|pessoas? juridicas?|relacionamento|analytics|contabil",
  "buscas": ["jurídico", "advogado", "direito", "paralegal", "contratos"],
  "jobicy": ["legal"],
  "pacotes": ["escritorio"],
  "habilidades": {
    "OAB": ["oab"], "Contratos": ["contratos", "elaboracao de contratos", "revisao de contratos"], "Peças processuais": ["pecas processuais", "peticoes", "contestacoes", "recursos"], "Contencioso cível": ["contencioso civel", "civel"], "Direito trabalhista": ["trabalhista", "direito do trabalho"], "Direito tributário": ["tributario", "direito tributario"], "Direito do consumidor": ["consumidor", "consumerista", "cdc"], "Direito empresarial": ["empresarial", "direito empresarial"], "Societário": ["societario"],
    "Audiências": ["audiencia", "audiencias"], "Prazos": ["prazos processuais", "controle de prazos", "prazos"], "PJe e e-SAJ": ["pje", "esaj", "e saj", "eproc", "projudi"], "Projuris ou similar": ["projuris", "legal one", "cpj", "astrea", "elaw", "espaider"], "LGPD": ["lgpd"], "Compliance": ["compliance"], "Pesquisa jurisprudencial": ["jurisprudencia", "pesquisa jurisprudencial"], "Acordos": ["acordos", "mediacao", "conciliacao"], "Due diligence": ["due diligence"], "Propriedade intelectual": ["propriedade intelectual", "inpi"], "Regulatório": ["regulatorio", "anvisa"]
  }
},
"Logística e compras": {
  "nome": "logística e compras",
  "diretos": {
    "Logística": "logistic[oa]|logistics",
    "Comprador": "compradora?|buyer|procurement",
    "Analista de compras": "(analista|assistente|auxiliar|especialista|consultora?)~(compras|suprimentos)|suprimentos",
    "Cadeia de suprimentos": "supply chain|cadeia de suprimentos",
    "Estoque": "estoque|estoquista|almoxarif[a-z]*|inventario",
    "Planejamento de demanda": "pcp|planejamento de demanda|demand planner|planejamento~producao|s op",
    "Transportes": "(analista|assistente|auxiliar)~(transportes?|fretes?|frotas?)",
    "Roteirizador": "roteirizadora?|roteirizacao",
    "Comércio exterior": "comercio exterior|comex|importacao|exportacao|despachante",
    "Expedição": "expedicao|conferente|separadora?",
    "Motorista": "motorista|entregadora?",
    "Operador de empilhadeira": "empilhadeira",
    "Torre de controle": "torre de controle|control tower"
  },
  "fora": "desenvolvedora?|developer|marketing|vendas|sales|software",
  "buscas": ["logística", "compras", "comprador", "supply chain", "suprimentos", "comércio exterior", "estoque"],
  "pacotes": ["escritorio"],
  "habilidades": {
    "Gestão de estoque": ["gestao de estoque", "controle de estoque", "estoque", "estoques"], "Inventário": ["inventario", "inventarios"], "WMS": ["wms"], "TMS": ["tms"], "Compras": ["compras", "processo de compras"], "Negociação com fornecedores": ["negociacao com fornecedores", "fornecedores", "gestao de fornecedores"], "Cotações": ["cotacao", "cotacoes"], "Compras estratégicas": ["strategic sourcing", "compras estrategicas"], "Fretes": ["frete", "fretes", "cte", "ct e"], "Roteirização": ["roteirizacao", "roteirizador"],
    "Transportes": ["transportadoras", "transportes", "transporte"], "Importação e exportação": ["importacao", "exportacao", "comex", "comercio exterior"], "Incoterms": ["incoterms"], "Siscomex": ["siscomex", "duimp"], "Planejamento de demanda": ["planejamento de demanda", "s op"], "PCP": ["pcp", "mrp"], "Notas fiscais": ["notas fiscais", "nota fiscal"], "Expedição": ["expedicao", "separacao", "picking"], "Empilhadeira": ["empilhadeira"], "CNH": ["cnh"], "Lean": ["lean", "5s", "kaizen"], "Logística reversa": ["logistica reversa"]
  }
},
"Saúde": {
  "nome": "saúde",
  "diretos": {
    "Enfermeiro": "enfermeir[oa]s?|nurse",
    "Técnico de enfermagem": "(tecnic[oa]|auxiliar)~enfermagem|enfermagem",
    "Médico": "medic[oa]s?|physician|telemedicina",
    "Psicólogo": "psicolog[oa]s?|psicologia|psicoterapeuta|terapeuta",
    "Nutricionista": "nutricionistas?|nutricao",
    "Farmacêutico": "farmaceutic[oa]s?",
    "Atendente de farmácia": "(atendente|auxiliar|balconista)~farmacia",
    "Fisioterapeuta": "fisioterapeutas?|fisioterapia",
    "Fonoaudiólogo": "fonoaudiolog[oa]s?",
    "Terapeuta ocupacional": "terapeuta ocupacional",
    "Dentista": "dentistas?|odontolog[a-z]*|saude bucal",
    "Biomédico": "biomedic[oa]s?|analises clinicas|flebotomista",
    "Pesquisa clínica": "pesquisa clinica|clinical research",
    "Auditor de saúde": "(auditora?|auditoria)~(contas medicas|saude|medica)|contas medicas",
    "Faturista hospitalar": "(faturista|faturamento)~(hospitalar|saude|medico)|hospitalar",
    "Veterinário": "veterinari[oa]s?",
    "Técnico de laboratório": "tecnic[oa]~(laboratorio|radiologia|analises)",
    "Cuidador": "cuidadora?",
    "Assistente social": "assistente social|servico social",
    "Educador físico": "educadora? fisic[oa]|personal trainer",
    "Navegador de pacientes": "navegadora?~(pacientes|cuidado)|linha de cuidado"
  },
  "fora": "desenvolvedora?|developer|software|vendas|sales|marketing|comercial|animal designer|organizacional|dados|customer success|growth|vendedora?|professora?",
  "buscas": ["enfermeiro", "enfermagem", "médico", "psicólogo", "nutricionista", "farmacêutico", "saúde"],
  "jobicy": ["healthcare"],
  "habilidades": {
    "Registro no conselho": ["coren", "crm ativo", "crp", "crn", "crf", "crefito", "cro", "crbm", "cress", "crfa", "crmv", "registro ativo", "registro no conselho"], "Telemedicina": ["telemedicina", "telessaude", "teleconsulta", "teleatendimento em saude", "teleorientacao"], "Prontuário eletrônico": ["prontuario eletronico", "prontuario", "prontuarios"], "Tasy ou MV": ["tasy", "soul mv", "sistema mv"], "Triagem": ["triagem", "protocolo de manchester", "classificacao de risco"], "Atendimento a pacientes": ["atendimento a pacientes", "atendimento ao paciente", "pacientes"],
    "UTI": ["uti", "terapia intensiva"], "Urgência e emergência": ["urgencia", "emergencia", "pronto socorro"], "Atenção primária": ["atencao primaria", "aps", "saude da familia"], "Saúde mental": ["saude mental"], "TCC": ["tcc", "terapia cognitivo comportamental"], "ABA": ["aba", "analise do comportamento"], "Vacinação": ["vacinacao", "vacinas"], "Coleta de sangue": ["coleta de sangue", "puncao venosa"], "Auditoria de contas": ["contas medicas", "auditoria em saude", "auditoria medica"], "Tabela TUSS e ANS": ["tuss", "ans", "cbhpm"], "Pesquisa clínica": ["pesquisa clinica", "gcp ich", "boas praticas clinicas"], "Farmacovigilância": ["farmacovigilancia"], "Vigilância e Anvisa": ["anvisa", "vigilancia sanitaria"], "Educação em saúde": ["educacao em saude", "promocao da saude"], "Saúde do trabalhador": ["saude ocupacional", "saude do trabalho", "enfermagem do trabalho", "medicina do trabalho"], "Gestão de crônicos": ["cronicos", "doencas cronicas"]
  }
},
"Educação": {
  "nome": "educação",
  "diretos": {
    "Professor": "professora?s?|teacher|docente",
    "Tutor": "tutora?|tutoria",
    "Monitor": "monitora?",
    "Instrutor": "instrutora?|instructor",
    "Pedagogo": "pedagog[oa]|pedagogic[oa]",
    "Designer instrucional": "(designer|design) instrucional|instructional designer|curriculum designer|learning designer",
    "Coordenador pedagógico": "coordenadora?~(pedagogic[oa]|curso)",
    "Conteudista educacional": "conteudista|autora?~(material|conteudo) didatico|material didatico|elaboradora?~questoes",
    "Orientador educacional": "orientadora? (educacional|pedagogic[oa]|de estudos)|mentora?~(estudos|alunos)",
    "Corretor de redações": "corretora?~redac(ao|oes)|avaliadora?~redac(ao|oes)",
    "Secretaria escolar": "secretari[oa] (escolar|academic[oa])|(assistente|analista|auxiliar) academic[oa]",
    "Educação a distância": "ead|educacao a distancia|educacional",
    "Intérprete de Libras": "libras",
    "Educação infantil": "educacao infantil|(auxiliar|assistente)~(sala|classe|creche)",
    "Bibliotecário": "bibliotecari[oa]"
  },
  "fora": "desenvolvedora?|developer|software|vendas|sales|imoveis|seguros|qualidade|marketing|camera",
  "buscas": ["professor", "tutor", "pedagógico", "designer instrucional", "educação", "ensino"],
  "jobicy": ["education"],
  "habilidades": {
    "Licenciatura": ["licenciatura", "licenciado", "licenciada"], "Pedagogia": ["pedagogia"], "Aulas online": ["aulas online", "aulas ao vivo", "aula online", "ensino online"], "EAD": ["ead", "educacao a distancia", "ensino a distancia"], "Moodle": ["moodle"], "Google Classroom": ["google classroom", "google sala de aula"], "Zoom ou Meet": ["zoom", "google meet", "teams"], "Planejamento de aulas": ["plano de aula", "planos de aula", "planejamento de aulas", "planejamento pedagogico"], "Material didático": ["material didatico", "materiais didaticos"],
    "BNCC": ["bncc"], "ENEM e vestibular": ["enem", "vestibular", "vestibulares"], "Correção de redação": ["correcao de redacao", "correcao de redacoes"], "Alfabetização": ["alfabetizacao"], "Educação infantil": ["educacao infantil"], "Educação especial": ["educacao especial", "educacao inclusiva"], "Ensino médio": ["ensino medio"], "Ensino superior": ["ensino superior", "graduacao"], "Matemática": ["matematica"], "Português": ["lingua portuguesa", "portugues"], "Ensino de inglês": ["ensino de ingles", "aulas de ingles"], "Libras": ["libras"], "Desenho instrucional": ["design instrucional", "desenho instrucional", "designer instrucional"], "Articulate ou Rise": ["articulate", "storyline", "scorm"], "Metodologias ativas": ["metodologias ativas"], "Acompanhamento de alunos": ["acompanhamento de alunos", "alunos"], "Canva": ["canva"]
  }
},
"Engenharia e arquitetura": {
  "nome": "engenharia e arquitetura",
  "diretos": {
    "Engenheiro civil": "engenheir[oa]~(civil|obras?|estruturas?|estrutural)|civil engineer",
    "Engenheiro mecânico": "engenheir[oa]~(mecanic[oa]|manutencao)|mechanical engineer",
    "Engenheiro eletricista": "engenheir[oa]~(eletric[oa]|eletricista|eletronic[oa]|energia)|electrical engineer",
    "Engenheiro de produção": "engenheir[oa]~(producao|processos?|industrial|manufatura|confiabilidade)|process engineer|manufacturing engineer",
    "Engenheiro ambiental": "engenheir[oa]~(ambiental|florestal|agronom[oa]|agricola)|(analista|consultora?)~(ambiental|meio ambiente|sustentabilidade)|esg",
    "Engenheiro químico": "engenheir[oa]~(quimic[oa]|alimentos|materiais|petroleo)|chemical engineer",
    "Segurança do trabalho": "seguranca do trabalho|sst|ehs|hse|qsms",
    "Arquiteto e urbanista": "arquitet[oa]~(urbanista|interiores|pleno)|arquitetura e urbanismo",
    "Projetista": "projetista|desenhista|cadista",
    "BIM": "bim|revit|autocad",
    "Orçamentista": "orcamentista",
    "Técnico em edificações": "tecnic[oa]~(edificacoes|obras?|eletrotecnica|eletronica|mecanica|manutencao|mecatronica|automacao)",
    "Automação industrial": "automacao industrial|clp|instrumentacao",
    "Energia solar": "fotovoltaic[oa]|energia solar",
    "Planejador de obras": "planejadora?~(obras?|manutencao)|(analista|engenheir[oa])~planejamento~obras?",
    "Engenheiro agrônomo": "agronom[oa]",
    "Geólogo": "geolog[oa]|geofisic[oa]|geoprocessamento|topograf[oa]|gis"
  },
  "com_contexto": {
    "Arquiteto": "arquitet[oa]",
    "Engenheiro": "engenheir[oa]",
    "Engenheiro de qualidade industrial": "engenheir[oa]~qualidade"
  },
  "contexto": "obras?|autocad|revit|crea|cau|construcao civil|industria|usina|instalacoes eletricas|edificacoes",
  "fora": "software|dados|data|cloud|nuvem|solucoes|sistemas|devops|ia|inteligencia artificial|machine learning|plataforma|redes|ti|seguranca da informacao|testes?|front end|back end|backend|frontend|full stack|fullstack|vendas|desenvolvedora?|mobile|prompt",
  "buscas": ["engenheiro civil", "engenheiro mecânico", "engenheiro eletricista", "projetista", "arquiteto", "segurança do trabalho", "BIM", "ambiental"],
  "habilidades": {
    "AutoCAD": ["autocad", "auto cad"], "Revit": ["revit"], "BIM": ["bim"], "SolidWorks": ["solidworks", "solid works"], "Inventor": ["inventor"], "SketchUp": ["sketchup"], "Civil 3D": ["civil 3d"], "TQS ou Eberick": ["tqs", "eberick"], "MS Project": ["ms project", "primavera"], "Excel": ["excel", "planilhas"], "Orçamento de obras": ["orcamento de obras", "orcamentacao", "sinapi", "orcamentos"], "Cronograma de obra": ["cronograma", "cronogramas"], "Leitura de projetos": ["leitura de projetos", "leitura e interpretacao de projetos", "desenho tecnico"], "CREA ou CAU": ["crea", "cau"],
    "Normas NR": ["nr 10", "nr 12", "nr 35", "normas regulamentadoras"], "ISO 9001": ["iso 9001"], "ISO 14001": ["iso 14001"], "Licenciamento ambiental": ["licenciamento ambiental"], "PGR e PCMSO": ["pgr", "pcmso", "ltcat"], "Lean Six Sigma": ["lean", "six sigma", "kaizen"], "Manutenção": ["manutencao preventiva", "manutencao preditiva", "manutencao"], "CLP": ["clp", "scada", "ihm"], "Instalações elétricas": ["instalacoes eletricas", "projetos eletricos"], "Hidráulica": ["hidraulica", "hidrossanitario", "projetos hidraulicos"], "Energia solar": ["fotovoltaico", "fotovoltaica", "energia solar"], "Gestão de obras": ["gestao de obras", "acompanhamento de obras", "fiscalizacao de obras"], "QGIS ou ArcGIS": ["qgis", "arcgis", "geoprocessamento"], "Power BI": ["power bi"], "MATLAB": ["matlab"], "FMEA": ["fmea"]
  }
}
}
}
