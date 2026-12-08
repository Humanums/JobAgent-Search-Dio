"""Painel de governança e métricas das fontes."""
from collections import Counter

import streamlit as st

from app.sources.source_manager import load_runtime
from app.sources.source_registry import can_enable, missing_credentials, read_catalog, selected_sources, set_enabled


def source_status(key, config, enabled, report):
    if config["availability"] == "externo":
        return "PESQUISA EXTERNA"
    if config["availability"] == "sem_conector":
        return "CADASTRADA SEM CONECTOR"
    if not can_enable(key, config) or key == "workday" and not report.get("last_query"):
        return "AGUARDANDO AUTORIZAÇÃO"
    if enabled and report.get("consultada") is False:
        return report["last_result"]
    if missing_credentials(config):
        return "AGUARDANDO CREDENCIAIS"
    if not enabled:
        return "DESATIVADA"
    if report.get("last_result") == "OK":
        return "INTEGRADA E OPERACIONAL" if report.get("validas") else "INTEGRADA SEM RESULTADOS"
    if report.get("last_result") == "ERRO":
        return ("ERRO DE CONEXÃO" if report.get("connection_error", True) else
                "FALHA DE CONFIGURAÇÃO OU RESPOSTA")
    return "AGUARDANDO CONSULTA"


def _reports(name, runtime):
    return [(label, state) for label, state in runtime.items()
            if isinstance(state, dict) and (label == name or label.startswith(name + " ("))]


def render_sources(runtime_path, result=None):
    with st.expander("Fontes de Recrutamento"):
        try:
            catalog = read_catalog()
        except (OSError, ValueError):
            st.error("O catálogo de fontes está indisponível.")
            return
        if not catalog:
            st.info("O catálogo está vazio.")
            return
        try:
            runtime = load_runtime(runtime_path)
        except (OSError, ValueError):
            st.warning("O histórico de consultas das fontes está indisponível.")
            runtime = {}
        for name, report in (result or {}).get("metricas_fontes", {}).items():
            current = runtime.get(name)
            if not isinstance(current, dict) or report["last_query"] >= current.get("last_query", ""):
                runtime[name] = {**(current if isinstance(current, dict) else {}), **report}

        enabled_keys = selected_sources(catalog)
        search = st.text_input("Pesquisar nome da fonte").strip().casefold()
        cols = st.columns(4)
        fields = ("country", "region", "category", "method")
        labels = ("País", "Região", "Categoria", "Método")
        filters = {}
        for col, field, label in zip(cols, fields, labels):
            options = sorted({item.get(field) or "Não informado" for item in catalog.values()})
            filters[field] = col.selectbox(label, ["Todos", *options], key=f"sources-filter-{field}")

        rows = []
        visible = {}
        for key, config in catalog.items():
            name = config["name"]
            if search and search not in name.casefold():
                continue
            if any(value != "Todos" and value != (config.get(field) or "Não informado")
                   for field, value in filters.items()):
                continue
            visible[key] = config
            for label, state in _reports(name, runtime) or [(name, {})]:
                rows.append({
                    "Fonte": label, "Categoria": config["category"], "País": config.get("country"),
                    "Região": config.get("region"), "Método": config["method"],
                    "Status": source_status(key, config, key in enabled_keys, state),
                    "Ativa": key in enabled_keys, "Recebidas": state.get("recebidas"), "Válidas": state.get("validas"),
                    "Após deduplicação": state.get("unicas"), "Última consulta (UTC)": state.get("last_query"),
                    "Erro": state.get("error_message"), "Origem": config["official_url"],
                })
        counts = Counter(row["Status"] for row in rows)
        st.caption(f"{len(visible)} de {len(catalog)} fontes no recorte · "
                   f"{counts['INTEGRADA E OPERACIONAL']} operacionais · "
                   f"{counts['INTEGRADA SEM RESULTADOS']} sem resultados · "
                   f"{counts['ERRO DE CONEXÃO']} com erro de conexão")
        if not rows:
            st.info("Nenhuma fonte corresponde aos filtros.")
            return
        st.dataframe(rows, hide_index=True, width="stretch", column_config={
            "Origem": st.column_config.LinkColumn("Origem"),
        })

        key = st.selectbox("Configurar fonte", list(visible), format_func=lambda item: catalog[item]["name"])
        config = catalog[key]
        st.caption(f"{config['method']} · {config['authentication']} · {config['commercial_status']}")
        st.caption(f"Atribuição: {config['attribution']} · Frequência: {config.get('frequency') or 'Não informada'}")
        credentials = missing_credentials(config)
        if credentials:
            st.info("Credenciais pendentes: " + ", ".join(credentials))
        elif config.get("credential_variables"):
            st.caption("Variáveis de credenciais presentes no ambiente.")
        if config.get("covered_by") in catalog:
            st.caption(f"Coleta compartilhada: {catalog[config['covered_by']]['name']}.")
        if not can_enable(key, config):
            st.info("A coleta automática depende de conector ou autorização.")
        else:
            enabled = st.checkbox("Ativa nas próximas consultas", value=config["enabled"], key=f"source-{key}")
            if st.button("Salvar ativação da fonte"):
                try:
                    set_enabled(key, enabled)
                except (OSError, ValueError):
                    st.error("Não foi possível salvar a ativação da fonte.")
                else:
                    st.rerun()

        history = []
        for label, state in _reports(config["name"], runtime):
            entries = state.get("history", [state])
            if isinstance(entries, list):
                history.extend({"Fonte": label, "Data (UTC)": entry["last_query"],
                                "Resultado": entry.get("last_result"), "Recebidas": entry.get("recebidas"),
                                "Válidas": entry.get("validas"), "Deduplicadas": entry.get("unicas"),
                                "Erro": entry.get("error_message")}
                               for entry in entries if isinstance(entry, dict) and entry.get("last_query"))
        if history:
            st.markdown("**Histórico de consultas**")
            st.dataframe(sorted(history, key=lambda entry: entry["Data (UTC)"], reverse=True),
                         hide_index=True, width="stretch")
