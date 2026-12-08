# CT-036 — Fechamento de homologação

**Rodada de 8 de dezembro de 2026, aproximadamente 17h25, horário de São Paulo.**  
**Parecer: manter o aceite pendente.** A evidência real do Jobicy e a comparação multifonte foram concluídas. Permanecem lacunas na confirmação de candidaturas, na homologação de ATS e na estabilidade da regressão de persistência no Windows.

## Consultas individuais e lote consolidado

Foram feitas seis consultas externas, uma por conector. A avaliação individual, a busca consolidada e a comparação Web/CLI reprocessaram o mesmo lote real, com perfil e históricos isolados. O replay mantém os dados idênticos e evita uma segunda sincronização do Jobicy. A seleção foi alterada apenas no ambiente de execução. Os catálogos e murais persistidos foram preservados.

| Fonte | Situação | Recebidas | Válidas | Descartadas | Únicas | Fora do recorte QA/BR | Compatíveis ≥60% |
|---|---|---:|---:|---:|---:|---:|---:|
| [Remote OK](https://remoteok.com/api) | Consultada | 101 | 100 | 1 | 100 | 100 | 0 |
| [Jobicy](https://jobicy.com/api/jobs?count=50) | Consultada | 50 | 50 | 0 | 50 | 50 | 0 |
| [Working Nomads](https://www.workingnomads.com/api/exposed_jobs/) | Consultada | 38 | 38 | 0 | 38 | 38 | 0 |
| [We Work Remotely](https://weworkremotely.com/remote-jobs.rss) | Consultada | 100 | 100 | 0 | 100 | 100 | 0 |
| [Remotive](https://remotive.com/api/remote-jobs) | Sucesso sem registros válidos | 15 | 0 | 15 | 0 | 0 | 0 |
| [Himalayas](https://himalayas.app/jobs/api/search?q=qa+engineer&country=BR&sort=recent) | Consultada | 20 | 19 | 1 | 19 | 13 | 5 |
| Gupy | Aguardando mural | 0 | 0 | 0 | 0 | 0 | 0 |
| **Total consolidado** | **Seis consultas bem-sucedidas** | **324** | **307** | **17** | **307** | **301** | **5** |

Os descartes de ingestão foram 15 registros sem termos de QA em Remotive, um sem termos de QA em Himalayas e um item sem título em Remote OK. Das 301 exclusões do recorte, 297 foram por cargo e quatro por falta de evidência de residência elegível. Cada execução individual coincidiu com o consolidado nas métricas e nos links por origem. O lote não apresentou duplicatas identificadas pelo pipeline. Os dois arquivos de murais estão vazios, e Gupy foi a única fonte ATS habilitada no catálogo para esta rodada.

## Jobicy

Foi executado **GET `https://jobicy.com/api/jobs?count=50`**, usando o conector existente. Os **50 registros recebidos foram válidos e únicos**, com **zero descarte de ingestão**. Os 50 links originais do Jobicy foram preservados; o feed público fornece a URL do anúncio no Jobicy, e o conector não recebeu uma URL direta ATS de candidatura neste lote. [Documentação do feed público](https://jobicy.com/jobs-rss-feed) · [50 links originais e motivos de exclusão](evidencias_ct036/fechamento/individuais.json)

No recorte QA/BR, 48 ficaram fora por cargo. Os dois registros reconhecidos pelo matcher como relacionados a QA traziam localizações **Canadá** e **Filipinas**, sem evidência de elegibilidade para residentes no Brasil. [QA Analyst](https://jobicy.com/jobs/168088-qa-analyst) · [QA Automation & DevOps Specialist](https://jobicy.com/jobs/168057-qa-automation-devops-specialist)

## Perfil QA e paridade

O perfil usou QA Automation Engineer, QA Engineer e Analista de Testes, modalidade remota e residência no Brasil. Os três cargos foram aplicados no pipeline compartilhado sobre os dados disponibilizados pelos conectores. A consulta de origem do Himalayas manteve `q=qa engineer&country=BR`. Os demais adaptadores mantiveram suas chamadas atuais. Os resultados refletem a janela do feed consultada, inclusive a primeira página de 50 itens do Jobicy.

Seis vagas do Himalayas passaram no recorte estrito, das quais cinco atingiram 60% e duas atingiram 75%. As outras fontes retornaram oportunidades válidas e tiveram seus links disponibilizados no painel. Nenhuma delas passou pelo recorte QA/BR nesta amostra. A pontuação do matcher foi preservada.

Web e CLI apresentaram as mesmas fontes, estados, contagens, motivos de descarte, vagas únicas e compatibilidade por fonte. As cinco vagas com 60% ou mais tiveram as mesmas chaves, pontuações e links originais nos dois clientes. As seis do recorte e os 307 registros válidos estão na evidência consolidada. [Coleta e links originais](evidencias_ct036/fechamento/coleta.json) · [Painel capturado via AppTest](evidencias_ct036/fechamento/dashboard.json) · [Saída CLI](evidencias_ct036/fechamento/cli.txt)

## Conferência individual dos links pendentes

A checagem usou requisições HTTP e Chrome headless, sem enviar formulários. HTTP 200 em uma página genérica, redirecionamento e presença em feed são evidências distintas da confirmação de uma vaga ativa.

| Anúncio | Origem do comportamento e situação da candidatura | Conclusão |
|---|---|---|
| [Himalayas / Vigil](https://himalayas.app/companies/vigil/jobs/senior-qa-automation-engineer-playwright?utm_source=api) | HTTP 403 com `CF-Mitigated: challenge`. Chrome também mostrou o desafio. Barreira na infraestrutura de proteção do domínio. O lote não publicou URL de candidatura separada. | Acesso direto e candidatura inconclusivos. |
| [Himalayas / Pavago](https://himalayas.app/companies/pavago/jobs/qa-automation-engineer-1742673287?utm_source=api) | Mesmo HTTP 403 e desafio nos dois clientes. O lote não publicou URL de candidatura separada. | Acesso direto e candidatura inconclusivos. |
| [Remote OK / CFRA Research](https://remoteOK.com/remote-jobs/remote-quality-assurance-engineer-enterprise-solutions-cfra-research-1138679) | O cliente HTTP recebeu 302 para a página inicial, em ciclo. Chrome abriu a página específica e mostrou o botão de candidatura `/l/1138679`. O link de candidatura fornecido pelo feed repetia o URL do anúncio. A rota do botão entrou em ciclo no cliente HTTP e, no Chrome, exibiu o mesmo anúncio, com a mesma URL canônica. | Página do anúncio confirmada no Chrome. Candidatura e estado ativo permanecem inconclusivos. |
| [Working Nomads / Proxify](https://www.workingnomads.com/job/go/2007928/) | O redirecionamento começa no Working Nomads. O destino da Proxify redirecionou de `career` para `talent` e retornou HTTP 200 com título genérico. Chrome exibiu desafio Cloudflare no fluxo. | Formulário genérico alcançado por HTTP. Vínculo com a vaga e estado ativo inconclusivos. |
| [FIESC / controle](https://fiesc.pandape.infojobs.com.br/Detail/4006566) | HTTP 200 e o mesmo título específico no Chrome. O lote anterior não publicou URL separada de candidatura. | Página do anúncio acessível. Candidatura, vigência e aderência QA não inferidas desta checagem. |

A [trilha de conferência](evidencias_ct036/fechamento/conferencia_links.json) registra cabeçalhos relevantes, etapas de redirecionamento, destinos de candidatura e evidências do Chrome. O cliente HTTP e o Chrome observaram comportamentos distintos no Remote OK, mas a infraestrutura do domínio não identificou a regra responsável pelo 302. Os desafios Cloudflare do Himalayas são evidência de controle no domínio e também ocorreram no Chrome, fora do JAS.

## Regressão e parecer

- **81/81** testes na reexecução com diretório temporário no workspace. **7/7** verificações específicas de Web/CLI na mesma execução. [Registro dos testes](evidencias_ct036/fechamento/regressao.txt)
- A primeira execução registrou **80 aprovados e um erro intermitente** de persistência concorrente do histórico no Windows em `os.replace` (`WinError 5`, acesso negado). O reteste passou, porém a causa do bloqueio de arquivo não foi comprovada nem corrigida nesta homologação.
- **Aceite pendente** pela candidatura inconclusiva nos anúncios citados, ausência de murais ATS configurados e falha intermitente de persistência observada. A pendência de evidência do Jobicy foi resolvida.

Alterações limitadas ao roteiro de homologação e aos artefatos de evidência no JobAgent-DIO. Matcher, License Manager e código de produção foram preservados. Nenhum commit, push ou publicação foi realizado.
