# CT-031 — Relatório de integração multifonte

Data: 07/12/2026. Ambiente: `C:\Projetos\JobAgent-DIO`, Windows, Python 3.12.6. O catálogo acompanha o código em `data/sources_catalog.json`. O guia de ativação está em `docs/FONTES_JAS.md`.

## Consultas reais

Resultados das rodadas diagnósticas feitas pelos adaptadores em 07/12. Contagens anteriores à deduplicação, ao ranking e ao filtro de compatibilidade. Os links são os retornados pelo conector ou, quando não houve vagas, a página da fonte. Eles demonstram a proveniência naquele momento. A abertura de cada anúncio individual e todas as combinações de região ficaram fora da rodada.

| Fonte | Recebidas | Válidas | Evidência |
| --- | ---: | ---: | --- |
| Remotive | 14 | 0 | [Fonte consultada](https://remotive.com/remote-jobs/api) |
| Himalayas | 20 | 19 | [Amostra de origem](https://himalayas.app/companies/rew-technology/jobs/always-hiring-at-rew-technology) |
| Remote OK | 100 | 99 | [Amostra de origem](https://remoteOK.com/remote-jobs/remote-client-success-manager-partnerships-cfra-research-1138677) |
| Jobicy | 50 | 50 | [Amostra de origem](https://jobicy.com/jobs/167875-enterprise-solutions-consultant-clinical-ehr-systems) |
| Working Nomads | 37 | 37 | [Amostra de origem](https://www.workingnomads.com/job/go/2068767/) |
| We Work Remotely | 100 | 100 | [Amostra de origem](https://weworkremotely.com/remote-jobs/lunavia-ai-drama-video-editor-2-5k-3k-mo-base-of-ad-spend-uncapped) |
| FIESC | 20 | 20 | [Amostra de origem](https://fiesc.pandape.infojobs.com.br/Detail/4006566) |
| Greenhouse | 229 | 229 | [Amostra de origem](https://job-boards.greenhouse.io/gitlab/jobs/8771512002) |
| Lever | 302 | 302 | [Amostra de origem](https://jobs.lever.co/palantir/6ed76ce8-4156-4b60-b120-403538bd66cd) |
| Ashby | 177 | 177 | [Amostra de origem](https://jobs.ashbyhq.com/notion/939da8ac-3f55-4e23-8b13-ed4867a8f4e0) |
| SmartRecruiters | 10 | 10 | [Amostra de origem](https://jobs.smartrecruiters.com/BoschGroup/744000165773689-internship-in-project-purchasing-engineer) |
| Workable | 2 | 2 | [Amostra de origem](https://apply.workable.com/j/DE00C95D83) |
| Recruitee | 0 | 0 | [Fonte consultada](https://tellent.recruitee.com/api/offers/) |
| Personio | 3 | 3 | [Amostra de origem](https://personio.jobs.personio.de/job/2919711) |
| BambooHR | 18 | 18 | [Amostra de origem](https://fulkrum.bamboohr.com/careers/269) |
| Teamtailor | 17 | 17 | [Amostra de origem](https://career.teamtailor.com/jobs/8845258-sales-development-representative-north-america) |

Remotive concluiu a consulta sem vagas de QA. Recruitee respondeu com lista vazia no quadro Tellent. Workable e Recruitee retornaram HTTP 404 em identificadores preliminares. BambooHR devolveu HTTP 302 no quadro preliminar. A segunda rodada consultou os quadros públicos Dispel, Tellent e Fulkrum e produziu as contagens acima. No Lever, 302 registros vieram do quadro público da Palantir, consultado em substituição ao quadro de demonstração usado no diagnóstico inicial.

## Dependências de autorização

- Adzuna, Jooble e Gupy têm conector e cobertura local. A consulta real requer as credenciais da fonte e, para Gupy, a conta da empresa.
- Arbeitnow tem conector com bloqueio antes da rede. A liberação depende de autorização comercial registrada. Workday tem conector e teste local de paginação, com bloqueio até autorização explícita para um mural externo.
- LinkedIn, Indeed, Catho, InfoJobs e Vagas.com permanecem disponíveis para pesquisa externa. Não fazem coleta pelo JAS.

## Regressão automatizada

Comando: `.venv/Scripts/python.exe -B -m unittest discover -s tests -v`. Resultado: **67 aprovados de 67, zero falhas**.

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

Os arquivos do motor de classificação e de identidade foram recuperados byte a byte do ZIP homologado. O matcher permaneceu no local, com seus pesos. O ZIP entregue e o ZIP do License Manager conservaram seus hashes SHA-256. A operação ficou restrita ao JobAgent-DIO e a dados temporários de diagnóstico, sem commit, push ou publicação.
