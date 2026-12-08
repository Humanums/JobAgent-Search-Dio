# CT-032 — Expansão e governança do JobAgent Search

**Data** 07/12/2026. **Ambiente** Windows, Python 3.12.6, `C:\Projetos\JobAgent-DIO`.

## Diagnóstico inicial

A CT-031 tinha 26 fontes cadastradas, 21 caminhos de consulta no registro de conectores, 5 referências externas e nenhum mural cadastrado em `company_boards.json`. O pipeline comum já coletava em paralelo, normalizava em `Job`, validava, deduplicava por identidade, aplicava o matcher e expunha a classificação no Web e no CLI. O painel já permitia ativação individual e mostrava a última contagem. O relatório anterior registrava 67 testes aprovados.

As lacunas eram cobertura limitada do catálogo, falta de filtros de governança, ausência de histórico de consultas e de um contrato explícito de proveniência exportável. As prioridades Remote OK, Jobicy, Working Nomads, We Work Remotely, Adzuna, Jooble, Greenhouse, Lever, Ashby, SmartRecruiters, Gupy e FIESC já tinham conectores. O trabalho preservou essas implementações sem replicá-las.

## Evolução e limites

| Etapa | Resultado |
| --- | --- |
| Catálogo | 99 entradas. 17 com conector sem chave ou autorização adicional registrada no catálogo, 4 com credencial pendente, 2 com autorização pendente, 57 de pesquisa externa e 19 ATS cadastrados sem conector. A classificação estática descreve a disponibilidade, enquanto o estado operacional depende de consulta bem-sucedida. |
| Conectores | Pinpoint consulta somente o quadro público de uma empresa. Reed usa a API Jobseeker documentada e exige `REED_API_KEY`. O diagnóstico local validou autenticação e paginação sem inventar uma consulta de produção. |
| Sistema FIESC | SESI e SENAI são referências da coleta compartilhada FIESC. IEL e Trabalhe na Indústria têm links oficiais, sem um coletor adicional. |
| Pipeline | IDs internos e nativos, identificador da fonte, descrição, metadados publicados, URLs de origem e candidatura quando explícita e data de coleta ficam na trilha entregue ao Web e exportada pelo CLI. Campos não fornecidos permanecem vazios e as origens são guardadas por grupo. |
| Dashboard | Filtros por país, região, categoria, método e nome. Exibe estado da conexão, ativação, credencial, autorização e resultados. O estado local retém até 30 consultas por fonte ou quadro, com gravação atômica. |
| Operação | Configuração e ativação da CT-031 foram preservadas. As novas fontes começam desativadas. Os murais usados no diagnóstico ficaram somente em memória. |

## Coleta pública ao vivo

Rodada de 07/12/2026, aproximadamente 12h45 no horário de São Paulo. Os dados vieram dos adaptadores originais e do novo Pinpoint. As consultas foram programadas uma única vez para a rodada, com dados de análise isolados. Os links abaixo são evidências retornadas pelas fontes. A disponibilidade da página individual depois da coleta depende da fonte.

| Fonte | Recebidos | Válidos | Após deduplicação | Evidência |
| --- | ---: | ---: | ---: | --- |
| Remotive | 14 | 0 | 0 | Consulta concluída sem oportunidade válida |
| Himalayas | 20 | 19 | 19 | [Anúncio retornado](https://himalayas.app/companies/pavago/jobs/qa-automation-engineer-1742673287?utm_source=api) |
| Remote OK | 101 | 100 | 100 | [Anúncio retornado](https://remoteOK.com/remote-jobs/remote-quality-assurance-engineer-enterprise-solutions-cfra-research-1138679) |
| Working Nomads | 37 | 37 | 37 | [Anúncio retornado](https://www.workingnomads.com/job/go/2007928/) |
| We Work Remotely | 100 | 100 | 100 | [Anúncio retornado](https://weworkremotely.com/remote-jobs/snowflake-account-executive-andean-region?utm_source=rss&utm_medium=feed&utm_campaign=remote-sales-and-marketing-jobs) |
| FIESC | 20 | 20 | 20 | [Anúncio retornado](https://fiesc.pandape.infojobs.com.br/Detail/4006566) |
| Greenhouse (gitlab) | 228 | 228 | 228 | [Anúncio retornado](https://job-boards.greenhouse.io/gitlab/jobs/8883003002) |
| Lever (ciandt) | 94 | 94 | 94 | [Anúncio retornado](https://jobs.lever.co/ciandt/9c39ee4f-7602-4f8d-8d04-c80d9c1c0e93) |
| Ashby (notion) | 177 | 177 | 177 | [Anúncio retornado](https://jobs.ashbyhq.com/notion/4bc0802c-b5e0-411c-be01-daaea2bc3ae0) |
| SmartRecruiters (BoschGroup) | 10 | 10 | 10 | [Anúncio retornado](https://jobs.smartrecruiters.com/BoschGroup/744000165776319-premaster-programm-controlling-fur-den-bereich-europa) |
| Workable (dispel) | 2 | 2 | 2 | [Anúncio retornado](https://apply.workable.com/j/DE00C95D83) |
| Recruitee (tellent) | 0 | 0 | 0 | Consulta concluída sem oportunidade válida |
| Personio (personio) | 16 | 16 | 16 | [Anúncio retornado](https://personio.jobs.personio.de/job/2919711) |
| BambooHR (fulkrum) | 18 | 18 | 18 | [Anúncio retornado](https://fulkrum.bamboohr.com/careers/269) |
| Teamtailor (career) | 17 | 17 | 17 | [Anúncio retornado](https://career.teamtailor.com/jobs/8833785-revenue-operations-internship-winter-2027-chicago) |
| Pinpoint (article) | 8 | 8 | 8 | [Anúncio retornado](https://article.pinpointhq.com/en/postings/12ef2eef-9cc1-4216-a7dd-ea5e5d8f2aaf) |

**Total global: 862 recebidos, 846 válidos, 846 únicos, 86 de alta aderência ao perfil de exemplo.** Remotive e Recruitee concluíram sem vagas válidas. Não houve falha de conexão. A rodada não continha duplicatas confirmadas. O teste de regressão com duas ocorrências equivalentes verificou uma única oportunidade com os dois IDs, as duas URLs de origem e a classificação REUTILIZAR.

Jobicy permanece integrado e tem evidência ao vivo da CT-031. Foi omitido nesta rodada para evitar consultas sucessivas dentro da janela de sincronização recomendada. Os dados do relatório CT-031 não foram incorporados às contagens atuais.

## Testes e defeitos

- Comando: `.venv/Scripts/python.exe -B -m unittest discover -s tests`. Resultado final: **75 aprovados de 75**, sem falhas. Inclui regressão CT-031, filtros e ativação do painel, persistência, histórico, paridade Web/CLI, timeout e erros HTTP, paginação, autenticação e proveniência.
- Uma execução intermediária falhou porque o teste do cadastro de vaga selecionava os campos do Streamlit pelo índice. O campo de pesquisa novo alterou a posição no DOM. A correção seleciona Cargo e Empresa por rótulo e mantém a mesma validação de erro de gravação.
- License Manager: **18/18 testes locais** com SQLite, a partir de uma cópia descartável do ZIP. A operação não homologou PostgreSQL, SMTP ou TLS de produção.

### Resultados individuais do JAS

| Caso | Resultado |
| --- | --- |
| `test_arbeitnow_gate_applies_to_environment_override (test_expanded_sources.ExpandedSourcesTests.test_arbeitnow_gate_applies_to_environment_override)` | Aprovado |
| `test_corporate_json_adapters (test_expanded_sources.ExpandedSourcesTests.test_corporate_json_adapters)` | Aprovado |
| `test_corporate_xml_adapters (test_expanded_sources.ExpandedSourcesTests.test_corporate_xml_adapters)` | Aprovado |
| `test_invalid_links_expiration_and_metadata (test_expanded_sources.ExpandedSourcesTests.test_invalid_links_expiration_and_metadata)` | Aprovado |
| `test_json_feeds_and_ats_normalize_native_fields (test_expanded_sources.ExpandedSourcesTests.test_json_feeds_and_ats_normalize_native_fields)` | Aprovado |
| `test_runtime_preserves_sources_across_concurrent_updates (test_expanded_sources.ExpandedSourcesTests.test_runtime_preserves_sources_across_concurrent_updates)` | Aprovado |
| `test_transport_timeout_and_http_429 (test_expanded_sources.ExpandedSourcesTests.test_transport_timeout_and_http_429)` | Aprovado |
| `test_workday_requires_permission_and_paginates (test_expanded_sources.ExpandedSourcesTests.test_workday_requires_permission_and_paginates)` | Aprovado |
| `test_conflicting_native_id_does_not_leak_a_view_between_versions (test_job_classification.ClassificationIntegrationTests.test_conflicting_native_id_does_not_leak_a_view_between_versions)` | Aprovado |
| `test_ct013_shared_identity_preserves_legacy_viewed_state_without_rewriting (test_job_classification.ClassificationIntegrationTests.test_ct013_shared_identity_preserves_legacy_viewed_state_without_rewriting)` | Aprovado |
| `test_manual_storage_preserves_review_candidates_and_suppresses_strong_duplicates (test_job_classification.ClassificationIntegrationTests.test_manual_storage_preserves_review_candidates_and_suppresses_strong_duplicates)` | Aprovado |
| `test_separate_searches_keep_conflicting_viewed_records (test_job_classification.ClassificationIntegrationTests.test_separate_searches_keep_conflicting_viewed_records)` | Aprovado |
| `test_ui_displays_all_decisions_and_review_keeps_both_records_and_history (test_job_classification.ClassificationIntegrationTests.test_ui_displays_all_decisions_and_review_keeps_both_records_and_history)` | Aprovado |
| `test_ct001_canonical_url_reuses_original_object (test_job_classification.ClassificationTests.test_ct001_canonical_url_reuses_original_object)` | Aprovado |
| `test_ct002_tracking_is_ignored_without_dropping_the_job_id (test_job_classification.ClassificationTests.test_ct002_tracking_is_ignored_without_dropping_the_job_id)` | Aprovado |
| `test_ct003_distinct_query_ids_remain_independent (test_job_classification.ClassificationTests.test_ct003_distinct_query_ids_remain_independent)` | Aprovado |
| `test_ct004_same_title_and_employer_with_distinct_links_requires_review (test_job_classification.ClassificationTests.test_ct004_same_title_and_employer_with_distinct_links_requires_review)` | Aprovado |
| `test_ct005_same_title_different_employer_is_a_new_opportunity (test_job_classification.ClassificationTests.test_ct005_same_title_different_employer_is_a_new_opportunity)` | Aprovado |
| `test_ct006_native_id_reuses_existing_record_unless_material_data_conflicts (test_job_classification.ClassificationTests.test_ct006_native_id_reuses_existing_record_unless_material_data_conflicts)` | Aprovado |
| `test_ct007_same_id_in_different_sources_is_not_enough (test_job_classification.ClassificationTests.test_ct007_same_id_in_different_sources_is_not_enough)` | Aprovado |
| `test_ct008_shared_url_between_sources_preserves_both_origins (test_job_classification.ClassificationTests.test_ct008_shared_url_between_sources_preserves_both_origins)` | Aprovado |
| `test_ct009_complete_linkless_metadata_reuses_record (test_job_classification.ClassificationTests.test_ct009_complete_linkless_metadata_reuses_record)` | Aprovado |
| `test_ct010_incomplete_metadata_does_not_merge_based_on_title_and_company (test_job_classification.ClassificationTests.test_ct010_incomplete_metadata_does_not_merge_based_on_title_and_company)` | Aprovado |
| `test_ct011_malformed_url_does_not_abort_the_batch (test_job_classification.ClassificationTests.test_ct011_malformed_url_does_not_abort_the_batch)` | Aprovado |
| `test_ct012_alternate_url_supplies_shared_identity (test_job_classification.ClassificationTests.test_ct012_alternate_url_supplies_shared_identity)` | Aprovado |
| `test_ct014_classifier_is_idempotent_and_does_not_mutate_inputs (test_job_classification.ClassificationTests.test_ct014_classifier_is_idempotent_and_does_not_mutate_inputs)` | Aprovado |
| `test_shared_url_with_conflicting_employer_or_description_needs_review (test_job_classification.ClassificationTests.test_shared_url_with_conflicting_employer_or_description_needs_review)` | Aprovado |
| `test_small_title_variation_without_shared_identity_requires_review (test_job_classification.ClassificationTests.test_small_title_variation_without_shared_identity_requires_review)` | Aprovado |
| `test_ambiguous_legacy_url_does_not_mark_distinct_native_ids (test_job_identity.IdentityHistoryTests.test_ambiguous_legacy_url_does_not_mark_distinct_native_ids)` | Aprovado |
| `test_cli_and_streamlit_share_identity_results_and_explicit_history (test_job_identity.IdentityHistoryTests.test_cli_and_streamlit_share_identity_results_and_explicit_history)` | Aprovado |
| `test_legacy_migration_uses_original_query_and_preserves_all_records (test_job_identity.IdentityHistoryTests.test_legacy_migration_uses_original_query_and_preserves_all_records)` | Aprovado |
| `test_save_manual_distinct_query_ids_and_malformed_link_do_not_break_search (test_job_identity.IdentityHistoryTests.test_save_manual_distinct_query_ids_and_malformed_link_do_not_break_search)` | Aprovado |
| `test_source_switch_preserves_seen_status_through_stored_aliases (test_job_identity.IdentityHistoryTests.test_source_switch_preserves_seen_status_through_stored_aliases)` | Aprovado |
| `test_adapters_retain_native_identifiers_and_alternate_urls (test_job_identity.JobIdentityTests.test_adapters_retain_native_identifiers_and_alternate_urls)` | Aprovado |
| `test_alternate_application_link_links_sources_without_collapsing_other_postings (test_job_identity.JobIdentityTests.test_alternate_application_link_links_sources_without_collapsing_other_postings)` | Aprovado |
| `test_ambiguous_shared_url_does_not_pick_first_provider_record (test_job_identity.JobIdentityTests.test_ambiguous_shared_url_does_not_pick_first_provider_record)` | Aprovado |
| `test_generic_career_link_does_not_override_two_posting_urls (test_job_identity.JobIdentityTests.test_generic_career_link_does_not_override_two_posting_urls)` | Aprovado |
| `test_linkless_records_use_company_title_and_description (test_job_identity.JobIdentityTests.test_linkless_records_use_company_title_and_description)` | Aprovado |
| `test_malformed_urls_fall_back_to_metadata (test_job_identity.JobIdentityTests.test_malformed_urls_fall_back_to_metadata)` | Aprovado |
| `test_query_ids_routes_and_repeated_values_are_distinct (test_job_identity.JobIdentityTests.test_query_ids_routes_and_repeated_values_are_distinct)` | Aprovado |
| `test_source_ids_are_scoped_and_same_source_conflicts_stay_separate (test_job_identity.JobIdentityTests.test_source_ids_are_scoped_and_same_source_conflicts_stay_separate)` | Aprovado |
| `test_tracking_fragment_and_trailing_slash (test_job_identity.JobIdentityTests.test_tracking_fragment_and_trailing_slash)` | Aprovado |
| `test_cli_entry_point_preserves_history_written_during_search (test_job_persistence.JobPersistenceTests.test_cli_entry_point_preserves_history_written_during_search)` | Aprovado |
| `test_concurrent_manual_and_web_cli_history_updates_preserve_all_records (test_job_persistence.JobPersistenceTests.test_concurrent_manual_and_web_cli_history_updates_preserve_all_records)` | Aprovado |
| `test_corrupt_history_allows_search_with_unknown_status_and_rejects_writes (test_job_persistence.JobPersistenceTests.test_corrupt_history_allows_search_with_unknown_status_and_rejects_writes)` | Aprovado |
| `test_corrupt_manual_file_is_never_overwritten (test_job_persistence.JobPersistenceTests.test_corrupt_manual_file_is_never_overwritten)` | Aprovado |
| `test_lock_is_shared_across_independent_processes (test_job_persistence.JobPersistenceTests.test_lock_is_shared_across_independent_processes)` | Aprovado |
| `test_null_history_entries_are_skipped_and_legacy_records_are_kept (test_job_persistence.JobPersistenceTests.test_null_history_entries_are_skipped_and_legacy_records_are_kept)` | Aprovado |
| `test_null_manual_entries_are_skipped_and_original_records_are_preserved (test_job_persistence.JobPersistenceTests.test_null_manual_entries_are_skipped_and_original_records_are_preserved)` | Aprovado |
| `test_busy_lock_reports_error_and_can_be_acquired_after_release (test_json_storage.JsonStorageTests.test_busy_lock_reports_error_and_can_be_acquired_after_release)` | Aprovado |
| `test_failed_replace_preserves_original_and_cleans_temporary (test_json_storage.JsonStorageTests.test_failed_replace_preserves_original_and_cleans_temporary)` | Aprovado |
| `test_missing_and_invalid_files (test_json_storage.JsonStorageTests.test_missing_and_invalid_files)` | Aprovado |
| `test_reads_bom_and_replaces_with_complete_utf8_json (test_json_storage.JsonStorageTests.test_reads_bom_and_replaces_with_complete_utf8_json)` | Aprovado |
| `test_activation_is_persisted_for_both_clients (test_source_governance.GovernanceTests.test_activation_is_persisted_for_both_clients)` | Aprovado |
| `test_complete_catalog_rejects_promoting_unimplemented_source (test_source_governance.GovernanceTests.test_complete_catalog_rejects_promoting_unimplemented_source)` | Aprovado |
| `test_duplicate_group_keeps_original_urls_and_native_ids (test_source_governance.GovernanceTests.test_duplicate_group_keeps_original_urls_and_native_ids)` | Aprovado |
| `test_panel_filters_catalog_and_saves_activation (test_source_governance.GovernanceTests.test_panel_filters_catalog_and_saves_activation)` | Aprovado |
| `test_pinpoint_ignores_expired_listings_and_hidden_salary (test_source_governance.GovernanceTests.test_pinpoint_ignores_expired_listings_and_hidden_salary)` | Aprovado |
| `test_reed_uses_basic_auth_and_bounded_pages (test_source_governance.GovernanceTests.test_reed_uses_basic_auth_and_bounded_pages)` | Aprovado |
| `test_runtime_preserves_older_attempt_and_latest_snapshot (test_source_governance.GovernanceTests.test_runtime_preserves_older_attempt_and_latest_snapshot)` | Aprovado |
| `test_states_distinguish_catalog_connectivity_and_empty_response (test_source_governance.GovernanceTests.test_states_distinguish_catalog_connectivity_and_empty_response)` | Aprovado |
| `test_distinct_company_identifiers_and_explicit_source_activation (test_source_manager.SourceManagerTests.test_distinct_company_identifiers_and_explicit_source_activation)` | Aprovado |
| `test_empty_success_and_failed_source_are_distinct (test_source_manager.SourceManagerTests.test_empty_success_and_failed_source_are_distinct)` | Aprovado |
| `test_fiesc_maps_only_posting_cards_on_public_board (test_source_manager.SourceManagerTests.test_fiesc_maps_only_posting_cards_on_public_board)` | Aprovado |
| `test_gupy_only_published_external_jobs_are_mapped (test_source_manager.SourceManagerTests.test_gupy_only_published_external_jobs_are_mapped)` | Aprovado |
| `test_invalid_catalog_keeps_legacy_sources (test_source_manager.SourceManagerTests.test_invalid_catalog_keeps_legacy_sources)` | Aprovado |
| `test_new_and_legacy_sources_pass_through_same_deduplication (test_source_manager.SourceManagerTests.test_new_and_legacy_sources_pass_through_same_deduplication)` | Aprovado |
| `test_no_new_network_calls_without_opt_in (test_source_manager.SourceManagerTests.test_no_new_network_calls_without_opt_in)` | Aprovado |
| `test_rss_parses_jobs_and_rejects_entity_declarations (test_source_manager.SourceManagerTests.test_rss_parses_jobs_and_rejects_entity_declarations)` | Aprovado |
| `test_smartrecruiters_uses_posting_url_and_detail_description (test_source_manager.SourceManagerTests.test_smartrecruiters_uses_posting_url_and_detail_description)` | Aprovado |
| `test_source_transport_never_exposes_secret_url_on_failure (test_source_manager.SourceManagerTests.test_source_transport_never_exposes_secret_url_on_failure)` | Aprovado |
| `test_form_sends_only_new_record_and_displays_write_failure (test_web_persistence.WebPersistenceTests.test_form_sends_only_new_record_and_displays_write_failure)` | Aprovado |
| `test_history_read_failure_warns_and_disables_marking (test_web_persistence.WebPersistenceTests.test_history_read_failure_warns_and_disables_marking)` | Aprovado |
| `test_manual_read_failure_keeps_external_search_available (test_web_persistence.WebPersistenceTests.test_manual_read_failure_keeps_external_search_available)` | Aprovado |
| `test_seen_write_failure_does_not_change_status_or_counts (test_web_persistence.WebPersistenceTests.test_seen_write_failure_does_not_change_status_or_counts)` | Aprovado |

## Arquivos

Criados: `app/sources/pinpoint_source.py`, `app/sources/reed_source.py`, `tests/test_source_governance.py` e este relatório.

Modificados: `data/sources_catalog.json`, `app/sources/source_registry.py`, `app/sources/source_manager.py`, `app/sources/source_http.py`, `app/sources/source_panel.py`, `app/sources/lever_source.py`, `app/sources/corporate_sources.py`, `app/sources/adzuna_source.py`, `app/sources/jooble_source.py`, `app/services/job_pipeline.py`, `app/main.py`, `tests/test_web_persistence.py`, `tests/test_expanded_sources.py` e `docs/FONTES_JAS.md`.

## Integridade e pendências

O SHA-256 do matcher, do histórico, das vagas manuais e do perfil de exemplo coincide com o manifesto de referência. Identidade, classificação e filtros homologados coincidem byte a byte com o ZIP entregue. Os manifestos arquivados dos projetos foram conferidos. O ZIP do License Manager conservou o SHA-256 `78d02a6699a3517aecd39acb5e0d03457baaa49ae7a352625d315e72c3c8e40c`. Nenhum projeto externo foi modificado. Nenhum commit, push ou publicação foi realizado.

**Homologação local aprovada para o escopo executado.** A coleta real com Adzuna, Jooble, Gupy e Reed requer credenciais autorizadas. Arbeitnow requer autorização comercial e Workday requer autorização do mural. Os portais externos e os ATS sem conector permanecem disponíveis no catálogo sem coleta; a implementação futura depende de interface pública compatível ou parceria.

Referências: [Reed Jobseeker API](https://www.reed.co.uk/developers/jobseeker), [FIESC Trabalhe Conosco](https://www.fiesc.com.br/trabalhe-conosco), [IEL Santa Catarina](https://carreiras.iel.org.br/SC), [Trabalhe na Indústria](https://fiesc.com.br/pt-br/trabalhe-na-industria), [Jobicy](https://jobicy.com/jobs-rss-feed).
