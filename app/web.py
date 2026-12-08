import hashlib
import streamlit as st
from app.jobs.identity import url_canonica

from app.services.job_pipeline import (
    executar_pipeline,
    HISTORY_PATH,
    marcar_vaga_visualizada,
    carregar_vagas_manuais,
    salvar_vagas_manuais,
)
from app.services.json_storage import ErroPersistencia
from app.sources.source_panel import render_sources


st.set_page_config(
    page_title="JobAgent | IA Express",
    page_icon="💼",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
.stApp {
    background: linear-gradient(180deg, #f7f9fc 0%, #ffffff 100%);
}
[data-testid="stSidebar"] {
    background-color: #f1f4f9;
    border-right: 1px solid #e3e7ee;
}
[data-testid="stMetric"] {
    background: white;
    border: 1px solid #e7eaf0;
    padding: 16px;
    border-radius: 12px;
}
.stButton > button {
    border-radius: 9px;
    font-weight: 600;
    min-height: 40px;
}
</style>
""", unsafe_allow_html=True)


def exibir_classificacao(item, chave):
    categoria = item["classificacao"]
    if item["requer_aprovacao"]:
        st.warning(f"{categoria} · {item['motivo']}")
    else:
        st.caption(f"{categoria} · {item['motivo']}")

    with st.expander("Ver evidências da classificação"):
        for evidencia in item["evidencias"]:
            st.text(evidencia)
        for origem in item["origens"]:
            identificador = origem["id_fonte"]
            st.text(origem["fonte"] + (f" · ID {identificador}" if identificador is not None else ""))
            for link in dict.fromkeys([origem["link"], *origem["links_alternativos"]]):
                if link:
                    st.text(link)
        for referencia in item["referencias"]:
            st.text(f"Vaga relacionada: {referencia['titulo']} · {referencia['empresa']}")
            if referencia["fonte"]:
                st.text(referencia["fonte"])
            if referencia["link"]:
                st.text(referencia["link"])
            if item["requer_aprovacao"]:
                for evidencia in referencia.get("evidencias", ()):
                    st.text(evidencia)
                if referencia["descricao"]:
                    st.text(referencia["descricao"])
        if item["requer_aprovacao"]:
            if item["vaga"].descricao:
                st.text("Descrição da oportunidade atual")
                st.text(item["vaga"].descricao)
            decisao = f"manter_separadas_{chave}"
            if st.button("Manter separadas", key=f"revisao_{chave}"):
                st.session_state[decisao] = True
            if st.session_state.get(decisao):
                st.info("Decisão desta sessão: manter as vagas separadas.")
            else:
                st.caption("As vagas permanecem separadas até revisão humana.")


def executar_busca():
    vagas_manuais = []
    try:
        vagas_manuais = carregar_vagas_manuais()
        st.session_state["erro_vagas_manuais"] = None
    except ErroPersistencia as erro:
        st.session_state["erro_vagas_manuais"] = str(erro)

    try:
        with st.spinner("Consultando fontes e analisando oportunidades..."):
            resultado = executar_pipeline(
                vagas_manuais=vagas_manuais,
                ocultar_visualizadas=False
            )

        st.session_state["resultado_pipeline"] = resultado
        st.session_state["erro_execucao"] = None

    except Exception as erro:
        st.session_state["erro_execucao"] = str(erro)


if "erro_vagas_manuais" not in st.session_state:
    try:
        carregar_vagas_manuais()
        st.session_state["erro_vagas_manuais"] = None
    except ErroPersistencia as erro:
        st.session_state["erro_vagas_manuais"] = str(erro)

if "resultado_pipeline" not in st.session_state:
    st.session_state["resultado_pipeline"] = None

if "erro_execucao" not in st.session_state:
    st.session_state["erro_execucao"] = None


st.title("💼 JobAgent | IA Express")
st.caption(
    "Inteligência artificial aplicada à busca e análise "
    "de oportunidades profissionais."
)

st.divider()


# ==========================================
# SIDEBAR
# ==========================================

with st.sidebar:
    st.header("🔎 Filtros")

    compatibilidade_minima = st.slider(
        "Compatibilidade mínima",
        min_value=0,
        max_value=100,
        value=60,
        step=5
    )

    ocultar_visualizadas = st.checkbox(
        "Ocultar vagas já visualizadas",
        value=False
    )

    if st.button(
        "🔎 Buscar oportunidades",
        use_container_width=True,
        type="primary"
    ):
        executar_busca()

    st.divider()

    with st.expander("➕ Cadastrar vaga manual"):

        with st.form("form_vaga_manual"):

            titulo = st.text_input("Cargo")

            empresa = st.text_input("Empresa")

            descricao = st.text_area(
                "Descrição e requisitos da vaga"
            )

            link = st.text_input("Link da candidatura")

            modalidade = st.selectbox(
                "Modalidade",
                ["remoto", "híbrido", "presencial"]
            )

            cadastrar = st.form_submit_button(
                "Adicionar vaga",
                use_container_width=True
            )

            if cadastrar:

                if not titulo.strip() or not empresa.strip():
                    st.error("Informe o cargo e a empresa.")

                else:
                    nova_vaga = {
                        "titulo": titulo.strip(),
                        "empresa": empresa.strip(),
                        "descricao": descricao,
                        "link": link.strip(),
                        "modelo_trabalho": modalidade
                    }

                    try:
                        salvar_vagas_manuais([nova_vaga])
                    except ValueError as erro:
                        st.error(
                            "Não foi possível salvar a vaga: "
                            + str(erro)
                        )
                    else:
                        st.success("Vaga adicionada e salva com sucesso!")
                        executar_busca()

    st.divider()

    st.caption("IA Express | JobAgent")
    st.caption("Versão de desenvolvimento")


# ==========================================
# ERROS
# ==========================================

if st.session_state["erro_execucao"]:
    st.error(
        "Não foi possível executar a busca: "
        + st.session_state["erro_execucao"]
    )

if st.session_state["erro_vagas_manuais"]:
    st.warning(
        "Vagas manuais indisponíveis. "
        + st.session_state["erro_vagas_manuais"]
    )


# ==========================================
# PAINEL PRINCIPAL
# ==========================================

resultado = st.session_state["resultado_pipeline"]
render_sources(HISTORY_PATH.with_name("sources_runtime.json"), resultado)

if resultado is None:

    st.info(
        "Clique em Buscar oportunidades para iniciar "
        "a pesquisa de vagas."
    )

    st.subheader("Como funciona")

    col1, col2, col3 = st.columns(3)

    col1.metric("Fontes de vagas", "2")
    col2.metric("Critérios de análise", "4")
    col3.metric("Ranking", "0–100%")

else:

    resumo = resultado["resumo"]

    if resultado.get("erro_historico"):
        st.warning(
            "Histórico indisponível. A marcação e a ocultação de vagas "
            "visualizadas ficam suspensas até a próxima busca bem-sucedida. "
            + resultado["erro_historico"]
        )

    st.subheader("📊 Painel de oportunidades")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Vagas encontradas",
        resumo["total_exibido"]
    )

    col2.metric(
        "Novas",
        resumo["novas"]
    )

    col3.metric(
        "Alta aderência",
        resumo["alta_aderencia"]
    )

    col4.metric(
        "Já visualizadas",
        resumo["visualizadas"]
    )

    st.caption(
        f"Coletadas: {resumo['total_coletado']} | "
        f"Únicas: {resumo['total_unico']}"
    )

    st.divider()

    # STATUS DAS FONTES

    st.subheader("🌐 Fontes de oportunidades")

    metricas = resultado.get("metricas_fontes", {})
    linhas = []
    for nome, status in resultado["fontes"].items():
        dados = metricas.get(nome, {})
        linhas.append({
            "Fonte": nome, "Resultado": status, "Consultada": dados.get("consultada"),
            "Recebidas": dados.get("recebidas"), "Válidas": dados.get("validas"),
            "Descartadas": dados.get("descartadas"), "Após deduplicação": dados.get("unicas"),
            "Compatíveis (≥ 60%)": dados.get("compativeis"),
            "Fora do escopo": ", ".join(
                f"{motivo} ({total})" for motivo, total in dados.get("fora_do_escopo", {}).items()
            ),
            "Motivos de descarte": ", ".join(
                f"{motivo} ({total})" for motivo, total in dados.get("motivos_descarte", {}).items()
            ),
        })
    if linhas:
        st.dataframe(linhas, hide_index=True, width="stretch")

    origens = [
        {"Fonte": origem["fonte"], "Cargo": origem.get("cargo"),
         "URL original": origem.get("url_original"), "Candidatura": origem.get("url_candidatura")}
        for origem in resultado.get("origens_coletadas", ())
    ]
    if origens:
        with st.expander("Links das oportunidades por fonte"):
            st.dataframe(sorted(origens, key=lambda origem: origem["Fonte"]), hide_index=True, width="stretch",
                         column_config={"URL original": st.column_config.LinkColumn(),
                                        "Candidatura": st.column_config.LinkColumn()})

    for erro in resultado["erros"]:
        st.warning(
            f"Falha na fonte {erro['fonte']}: "
            f"{erro['mensagem']}"
        )

    st.divider()

    # FILTRO DOS RESULTADOS

    vagas_exibidas = [
        item
        for item in resultado["resultados"]
        if item["compatibilidade_geral"] >= compatibilidade_minima
        and not (
            ocultar_visualizadas
            and item["status"] == "JÁ VISUALIZADA"
        )
    ]

    st.subheader("🎯 Oportunidades classificadas")

    st.caption(
        f"{len(vagas_exibidas)} oportunidades correspondem "
        "aos filtros selecionados."
    )

    if not vagas_exibidas:

        st.info(
            "Nenhuma oportunidade encontrada com os filtros atuais."
        )

    for item in vagas_exibidas:

        vaga = item["vaga"]

        chave = hashlib.sha1(
            item["chave"].encode("utf-8")
        ).hexdigest()[:16]

        with st.container(border=True):

            col_titulo, col_score = st.columns([4, 1])

            with col_titulo:

                st.subheader(vaga.titulo)
                if item.get("classificacao"):
                    exibir_classificacao(item, item["chave"])
                for campo, rotulo in (("localizacao", "Localização"), ("publicada_em", "Publicação"),
                                      ("salario", "Salário informado")):
                    valor = item.get("metadados", {}).get(campo)
                    if valor:
                        st.text(f"{rotulo}: {valor}")

                st.caption(
                    f"🏢 {vaga.empresa} | "
                    f"Fonte: {item['fonte']} | "
                    f"Modalidade: {vaga.modelo_trabalho}"
                )

            with col_score:

                st.metric(
                    "Compatibilidade",
                    f"{item['compatibilidade_geral']:.1f}%"
                )

            st.progress(
                min(
                    max(item["compatibilidade_geral"], 0),
                    100
                ) / 100
            )

            if item["status"] == "NOVA":
                st.info("Oportunidade nova")
            elif item["status"] == "JÁ VISUALIZADA":
                st.success("Já visualizada")
            else:
                st.caption("Status de visualização indisponível.")

            with st.expander("Ver análise detalhada"):

                c1, c2 = st.columns(2)

                c1.metric(
                    "Compatibilidade técnica",
                    f"{item['compatibilidade_tecnica']:.1f}%"
                )

                c2.metric(
                    "Compatibilidade com cargo",
                    f"{item['compatibilidade_cargo']:.1f}%"
                )

                c1.metric(
                    "Modalidade",
                    f"{item['compatibilidade_modelo']:.1f}%"
                )

                c2.metric(
                    "Experiência",
                    f"{item['compatibilidade_experiencia']:.1f}%"
                )

                st.write("**Tecnologias identificadas**")

                st.write(
                    ", ".join(item["tecnologias_encontradas"])
                    or "Nenhuma identificada."
                )

                st.write("**Tecnologias ausentes**")

                st.write(
                    ", ".join(item["tecnologias_ausentes"])
                    or "Nenhuma."
                )

                st.write(
                    f"Experiência exigida: "
                    f"{item['anos_exigidos']} anos."
                )

            col_link, col_status = st.columns([2, 2])

            with col_link:

                if url_canonica(vaga.link):

                    st.link_button(
                        "🔗 Acessar candidatura",
                        vaga.link,
                        use_container_width=True
                    )

                else:
                    st.caption("Link de candidatura indisponível.")

            with col_status:

                if item["status"] == "NOVA":

                    if st.button(
                        "Marcar como visualizada",
                        key=f"visualizada_{chave}",
                        use_container_width=True
                    ):

                        try:
                            marcar_vaga_visualizada(item)
                        except ErroPersistencia as erro:
                            st.error(f"Não foi possível marcar a vaga. {erro}")
                        else:
                            item["status"] = "JÁ VISUALIZADA"
                            resumo["novas"] -= 1
                            resumo["visualizadas"] += 1
                            st.rerun()

    st.divider()

    st.caption(
        "JobAgent | IA Express — Sistema de apoio "
        "à busca e classificação de oportunidades."
    )
