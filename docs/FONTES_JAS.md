# CT-031 — Fontes de recrutamento

O catálogo está em `data/sources_catalog.json`. As métricas da última consulta são armazenadas em `data/sources_runtime.json`, com data UTC e contagens de registros recebidos, válidos e distintos por fonte. A mesma oportunidade pode contar como distinta em mais de uma fonte, quando há mais de uma origem. Web e CLI usam a mesma configuração. A página do produto permite alterar a ativação. A variável de ambiente `JAS_SOURCES` acrescenta fontes à seleção habilitada no catálogo para uma execução.

Cadastre empresas em `data/company_boards.json` usando `provider`, `board`, `company` e, opcionalmente, `enabled`. A configuração anterior em `data/company_boards/boards.json` segue legível quando o arquivo novo estiver ausente. Configure Adzuna, Jooble e Gupy com as variáveis descritas no catálogo. O token Gupy deve corresponder à única empresa Gupy configurada.

Arbeitnow só consulta se `commercial_authorized` for explicitamente verdadeiro no catálogo, depois da autorização comercial. Workday exige `authorized: true`, `shard` e `site` por empresa, para um mural externo autorizado. LinkedIn, Indeed, Catho, InfoJobs e Vagas.com disponibilizam somente links de pesquisa externa no painel.

Workday limita a coleta a três páginas de vinte vagas. SmartRecruiters consulta até dez detalhes. As demais integrações usam a página ou feed disponibilizado pelo provedor. Campos não publicados permanecem ausentes. A URL de cada origem e as alternativas ficam na trilha de classificação e na exportação CLI. As consultas enviam aos provedores somente os parâmetros da fonte, sem perfil, currículo ou histórico.

Referências para publicação e atribuição: [Remotive](https://remotive.com/remote-jobs/api), [Remote OK](https://www.remoteok.com/faq), [Jobicy](https://jobicy.com/jobs-rss-feed), [We Work Remotely](https://weworkremotely.com/api-terms-and-guidelines), [Workable](https://help.workable.com/hc/en-us/articles/115012771647-Using-the-Workable-API-to-create-a-careers-page), [Personio](https://support.personio.de/hc/en-us/articles/207576365-Integrate-jobs-from-Personio-into-your-website-via-XML) e [Teamtailor](https://support.teamtailor.com/en/articles/11171756-rss-feed-how-to-guide).

## Governança CT-032

O painel reúne as 99 referências catalogadas e diferencia a existência do conector do resultado da última consulta. São mantidas até 30 consultas por fonte ou quadro no arquivo local de estado. O Pinpoint usa o identificador do quadro público por empresa. Reed exige REED_API_KEY no ambiente. SESI e SENAI usam o mural compartilhado da FIESC. Consulte o [relatório CT-032](RELATORIO_CT-032.md) para ver os dados desta rodada.

## Execução multifonte CT-036

`JAS_SOURCES` acrescenta IDs do catálogo às fontes habilitadas. As credenciais, autorizações e configurações de mural continuam obrigatórias. O painel exibe a situação e as contagens de cada fonte na última busca e oferece a tabela de links originais por origem.

Para restringir os resultados pelo cargo, modalidade e residência declarados no perfil, configure `"busca_estrita": true` em `data/profile.json`. O filtro exige evidência de residência nos dados publicados quando `pais` estiver preenchido. Sem a opção, mantém-se o ranking pelos critérios existentes. Consulte as evidências em [CT-036](RELATORIO_CT-036.md).
