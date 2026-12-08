# CT-036 — Correção da pesquisa multifonte

**Data** 07/12/2026, horário de São Paulo. **Ambiente** JobAgent-DIO, validação local.

## Causa identificada e correção

Na configuração local anterior, Remotive, Himalayas e Gupy estavam habilitadas. Gupy estava sem mural. Os demais conectores eram opt-in. Além disso, `JAS_SOURCES` substituía as fontes adicionais habilitadas no catálogo e uma falha de configuração ATS podia descartar todo o lote adicional. A CT-036 preserva as fontes habilitadas, soma IDs de ambiente, valida cadastro e pré-requisitos e trata o erro individualmente. O executor não possui fallback exclusivo para Himalayas nem interrompe a coleta após seu retorno. A reprodução exata da pesquisa manual de 22 registros não estava disponível.

O Web mostra a tabela da rodada por fonte, incluindo sucesso vazio, falhas e pendências. O detalhamento de links inclui todas as vagas válidas da coleta, inclusive as que ficaram fora do perfil. O CLI imprime as mesmas métricas e mantém origens no JSON de exportação. O histórico de visualização passa a registrar as origens conhecidas sem reescrever registros existentes. As origens são preservadas durante a deduplicação e registros de coletor sem identificador de fonte são rejeitados. Pesos, regras de classificação, chaves de identidade e License Manager foram preservados. Foi corrigida também uma chamada de facetas incompatível com a assinatura do matcher no workspace.

O perfil de homologação usa `busca_estrita: true` com os cargos e tecnologias solicitados. O recorte considera cargo, modalidade e evidência de localização por ocorrência, após deduplicação, sem modificar a pontuação. Ocorrências sem evidência suficiente ficam fora desse recorte. Uma origem alternativa válida mantém a oportunidade no resultado. Sem a opção, o comportamento de ranking anterior é preservado. O país é avaliado pelos campos fornecidos no anúncio e a amostra de links foi conferida separadamente.

## Auditoria das fontes prioritárias

| Fontes | Situação |
|---|---|
| Himalayas, Remotive, Remote OK, Working Nomads, We Work Remotely | Conector real. Consultas da amostra abaixo. A evidência de Working Nomads é local, com uso comercial ainda não homologado no catálogo. |
| Jobicy | Conector real com teste de origem. O retorno da primeira tentativa ao vivo não ficou na evidência consolidada. Uma nova chamada imediata foi omitida para respeitar o intervalo do provedor. |
| Arbeitnow | Conector presente. Coleta depende de autorização comercial explícita. |
| Reed | Conector presente. Credencial `REED_API_KEY` pendente na rodada. |
| Remote.co, Jobspresso, Dynamite Jobs, JustRemote | Referências para pesquisa externa. |
| Gupy | API documentada com token da conta. Rodada bloqueada por falta de mural cadastrado. |
| LinkedIn Jobs, Indeed, Vagas.com, Catho, InfoJobs, GeekHunter, Programathor, Coodesh, Revelo, Remotar, Get on Board | Referências para pesquisa externa. A coleta pública do mural específico do Sistema FIESC é um conector próprio. |
| Robert Half, Randstad, ManpowerGroup, Experis, Adecco, Hays, Michael Page, Page Personnel, LHH, Robert Walters, Korn Ferry, Gi Group, Talenses, Luandre, Foursales, Cia de Talentos | Pesquisa externa no catálogo. Nenhuma foi contabilizada como integração operacional. |
| Greenhouse, Lever, Ashby, SmartRecruiters, Workable, Recruitee, Personio, BambooHR, Teamtailor, Pinpoint | Conectores de mural existentes, sem mural ativo no cadastro local. A CT-032 tem evidências de testes anteriores. |
| Workday | Conector existente condicionado a mural, shard, site e autorização específica. |
| SAP SuccessFactors | ATS catalogado, sem conector. |
| FIESC | Conector do mural público consultado nesta rodada. |
| Adzuna e Jooble | Conectores no registro. Dependem das credenciais de API e estavam desabilitados. |

## Rodada real e comparação

Foram selecionadas as fontes habilitadas no catálogo (Remotive, Himalayas, Gupy) e, somente para a homologação, Remote OK, Working Nomads, We Work Remotely, FIESC, Reed e Arbeitnow. Cada canal elegível teve sua resposta coletada individualmente. A busca consolidada e a comparação Web/CLI reprocessaram o mesmo lote real para manter o conjunto de entradas e evitar consultas repetidas. Foram usados perfil e históricos de teste isolados. Os três registros manuais preexistentes no workspace ficaram fora da evidência dos dois clientes.

| Fonte | Estado | Recebidas | Válidas | Descartadas na ingestão | Únicas por fonte | Fora do escopo | Compatíveis ≥60% |
|---|---|---:|---:|---:|---:|---:|---:|
| Remotive | Sucesso sem válidas | 14 | 0 | 14 | 0 | 0 | 0 |
| Himalayas | Sucesso | 20 | 19 | 1 | 19 | 14 | 4 |
| Remote OK | Sucesso | 100 | 99 | 1 | 99 | 99 | 0 |
| Working Nomads | Sucesso | 37 | 37 | 0 | 37 | 37 | 0 |
| We Work Remotely | Sucesso | 100 | 100 | 0 | 100 | 100 | 0 |
| FIESC | Sucesso | 20 | 20 | 0 | 20 | 20 | 0 |
| Gupy | Aguardando mural | 0 | 0 | 0 | 0 | 0 | 0 |
| Reed | Aguardando credencial | 0 | 0 | 0 | 0 | 0 | 0 |
| Arbeitnow | Aguardando autorização | 0 | 0 | 0 | 0 | 0 | 0 |
| **Total** | **Seis consultas bem-sucedidas** | **291** | **275** | **16** | **275** | **270** | **4** |

Dos 16 descartes de ingestão, 15 foram registros sem termos de QA nos conectores legados e um foi um item sem título do Remote OK. As 270 exclusões do recorte estrito correspondem a 268 por cargo e duas por evidência insuficiente de elegibilidade no Brasil. Cinco vagas ficaram no recorte, todas do Himalayas, e quatro atingiram 60%. Não houve distribuição forçada por fonte. O lote real não continha duplicatas confirmadas. Os testes de regressão verificam uma duplicata controlada com preservação de ambas as origens e dos links.

A primeira tentativa sob sandbox registrou falhas de socket. A coleta pública executada com acesso de rede recuperou a rodada. Não houve falha de conexão na rodada consolidada acima. A conferência HTTP dos anúncios é independente: dois links diretos do Himalayas retornaram 403, um link do Remote OK entrou em ciclo de redirecionamento, o link do Working Nomads abriu um formulário de candidatura da Proxify e o da FIESC abriu a página da vaga com HTTP 200. O feed registra a residência elegível para a amostra de QA no Brasil. A listagem pública indexada do Himalayas e registros independentes corroboram cargo e localização, sem confirmar acesso direto a todos os anúncios. [Listagem Playwright do Himalayas](https://himalayas.app/jobs/playwright) · [Vigil](https://jobs.codemind.site/jobs/senior-qa-automation-engineer-playwright-vigil-6b16afc9298faf01d3bf7a63) · [Beltis](https://withmira.dev/pt-BR/jobs/beltis-tecnologia-analista-de-testes-senior)

## Evidências e aceite

- [Coleta por fonte e links originais de todas as vagas válidas](evidencias_ct036/coleta.json)
- [Tabelas capturadas da execução Web pelo AppTest](evidencias_ct036/dashboard.json)
- [Saída do CLI para o mesmo lote](evidencias_ct036/cli.txt)
- [Conferência da amostra de links](evidencias_ct036/conferencia_links.json)
- [Casos automatizados CT-036](../tests/test_ct036_multifonte.py)

CT-036-001 a 011, 013 e 014 foram cobertos pelos testes identificados no arquivo da CT. CT-036-012 foi exercitado no AppTest e no CLI com o mesmo lote real, comparando contagens, chaves, pontuação e URLs na faixa de 60%. CT-036-015 executou a suíte local disponível, com 81 testes aprovados, incluindo as regressões das CT-031/032 e os filtros existentes. O workspace não continha uma suíte identificada como CT-035.

**Aceite final pendente.** O núcleo e a paridade foram verificados com dados reais. Ainda falta evidência isolada e consolidada de Jobicy nessa rodada, verificação direta de parte dos anúncios e homologação das fontes dependentes de credencial, autorização ou mural. Nenhuma fonte de pesquisa externa foi convertida automaticamente em coletor.

## Backup

`CT-036-backup-20261207-175545.zip`, SHA-256 `39F59438210828B3A4AECA81F305E7DFE4FCE3B52DFBEF704B52EEDED7E554AC`. Antes da mudança, os hashes dos arquivos de projeto foram comparados com os respectivos conteúdos no ZIP. Para rollback, restaurar a cópia do código e da configuração em local separado, conferindo os históricos mais recentes antes de substituir arquivos de dados. Nenhum commit, push ou publicação foi realizado.
