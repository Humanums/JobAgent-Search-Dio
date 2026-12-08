# JobAgent Search | IA Express

O JobAgent Search (JAS) reúne oportunidades de emprego de fontes nacionais e internacionais, compara os anúncios com um perfil profissional e ajuda a acompanhar vagas já consultadas. O projeto foi preparado para apresentação à DIO.

**Responsável:** Marcos Antônio de Souza Santos.

## Funcionalidades

- Busca multifonte com o mesmo pipeline no dashboard Web e na CLI.
- Catálogo de fontes com ativação individual, diagnósticos e contagens por consulta.
- Normalização e deduplicação com preservação das origens e dos links originais.
- Matcher por cargo, tecnologias, modalidade e experiência.
- Classificação de oportunidades em `REUTILIZAR`, `REVISAR` e `CRIAR`, cadastro manual e histórico de visualizações.
- Exportação local do ranking pela CLI e detalhamento dos resultados por fonte no dashboard.

## Arquitetura

| Diretório | Responsabilidade |
|---|---|
| `app/web.py` e `app/main.py` | Dashboard Streamlit e interface de terminal |
| `app/sources/` | Catálogo operacional, seleção de conectores, coleta e diagnósticos |
| `app/services/` | Pipeline compartilhado, classificação, filtros e persistência local |
| `app/jobs/` e `app/matcher/` | Modelo de vaga, identidade e pontuação de compatibilidade |
| `data/` | Catálogo de fontes, tecnologias, configuração de murais e perfil de exemplo |
| `tests/` e `docs/` | Regressão automatizada e evidências de entrega |

O fluxo é **fonte → normalização → classificação e deduplicação → matcher → Web/CLI**. O ambiente homologado usa Windows, Python 3.12, Streamlit, Requests e arquivos JSON locais. A lista de dependências está em [requirements.txt](requirements.txt).

## Instalação e execução

Use Python 3.12 e execute os comandos na raiz do projeto, em PowerShell. A consulta ao vivo exige acesso à Internet.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Abra o dashboard e acesse o endereço exibido pelo Streamlit, normalmente `http://localhost:8501`.

```powershell
.\.venv\Scripts\python.exe -m streamlit run app/web.py
```

Para executar a busca pela CLI:

```powershell
.\.venv\Scripts\python.exe -m app.main
```

A CLI exporta o ranking de vagas com pelo menos 60% de compatibilidade para `data/resultados.json`. Web e CLI permitem decidir quando marcar vagas como visualizadas.

## Configuração

A aplicação usa [data/profile.example.json](data/profile.example.json) quando `data/profile.json` estiver ausente. Para personalizar:

```powershell
Copy-Item data/profile.example.json data/profile.json
```

Edite cargos, tecnologias, modalidade e experiência em `data/profile.json`. O campo opcional `busca_estrita` aplica os critérios de cargo, modalidade e residência do perfil ao resultado compartilhado. O [guia de fontes](docs/FONTES_JAS.md) descreve o catálogo, os murais e os controles de ativação.

As credenciais de fontes opcionais devem ser fornecidas no ambiente do processo. Use os nomes em [.env.example](.env.example) como referência. As buscas públicas configuradas independem de chaves de IA. A variável `JAS_SOURCES` pode acrescentar IDs do catálogo à seleção, sujeita aos requisitos de cada conector. Mantenha senhas, tokens, currículos e perfis pessoais fora do versionamento.

## Testes

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests
```

A suíte usa respostas controladas para verificar coleta, matcher, classificação, identidade, persistência e o dashboard. A homologação externa e o teste de paridade sobre vagas reais estão documentados separadamente.

## Histórico de entrega

| CT | Entrega e evidência |
|---|---|
| CT-031 | Expansão inicial das fontes e integração ao pipeline. [Relatório](docs/RELATORIO_CT-031.md) |
| CT-032 | Governança do catálogo, métricas e proveniência. [Relatório](docs/RELATORIO_CT-032.md) |
| CT-036 | Correção da seleção multifonte, isolamento de falhas, identificação de origens e evidências Web/CLI. [Relatório](docs/RELATORIO_CT-036.md) · [Fechamento da homologação](docs/RELATORIO_CT-036_FECHAMENTO.md) |

## Limitações conhecidas

- O catálogo inclui referências externas e fontes dependentes de autorização, credencial ou mural. Os cadastros ATS de exemplo estão vazios.
- O acesso a uma página de anúncio e seu status de candidatura dependem do provedor. A CT-036 registrou bloqueios externos, redirecionamentos inconclusivos e aceite final pendente.
- A homologação documentou um erro intermitente na substituição atômica do histórico no Windows. A reexecução passou, e a limitação permanece registrada.
- O License Manager é um componente separado e foi preservado. Sua validação SQLite local não cobre PostgreSQL, SMTP ou TLS de produção.

Consulte o [relatório de encerramento](docs/RELATORIO_RELEASE_FINAL.md) para o estado da entrega.
