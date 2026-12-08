from pathlib import Path

from app.services.job_pipeline import (
    carregar_catalogo,
    carregar_perfil,
    carregar_vagas_manuais,
    executar_pipeline,
    registrar_visualizadas_cli,
)
from app.services.json_storage import ErroPersistencia, bloquear_json, gravar_json_atomico


DATA_DIR = Path(__file__).resolve().parents[1] / "data"
CAMPOS_RESULTADO = (
    "status", "compatibilidade_geral", "compatibilidade_tecnica",
    "compatibilidade_cargo", "compatibilidade_modelo", "anos_exigidos",
    "compatibilidade_experiencia", "tecnologias_exigidas",
    "tecnologias_encontradas", "tecnologias_ausentes",
)


def main():
    perfil_local = DATA_DIR / "profile.json"
    perfil = carregar_perfil(
        perfil_local if perfil_local.exists() else DATA_DIR / "profile.example.json"
    )
    catalogo = carregar_catalogo(DATA_DIR / "technologies.json")
    historico = DATA_DIR / "historico_vagas.json"
    try:
        vagas_manuais = carregar_vagas_manuais(DATA_DIR / "vagas_manuais.json")
    except ErroPersistencia as erro:
        print(f"Vagas manuais indisponíveis. {erro}")
        vagas_manuais = []

    print("JobAgent iniciado com sucesso!")
    print(f"Cargo alvo: {perfil['cargo_alvo']}")
    print(f"Modelo de trabalho: {perfil.get('modelo_trabalho', '')}")
    print(f"Tecnologias: {perfil['tecnologias']}")
    ocultar = input("Ocultar vagas já visualizadas nesta execução? [S/N]: ").strip().lower() == "s"
    busca = executar_pipeline(
        perfil=perfil, catalogo=catalogo, vagas_manuais=vagas_manuais,
        historico_path=historico, ocultar_visualizadas=ocultar,
    )
    if busca["erro_historico"]:
        print(f"Histórico indisponível. {busca['erro_historico']}")
    for fonte, dados in busca.get("metricas_fontes", {}).items():
        print(f"{fonte}: {dados['last_result']} | recebidas {dados['recebidas']} | válidas {dados['validas']} | "
              f"descartadas {dados['descartadas']} | únicas {dados['unicas']} | compatíveis (>= 60%) {dados['compativeis']}")
        for motivo, total in dados["motivos_descarte"].items():
            print(f"  {motivo}: {total}")
        for motivo, total in dados.get("fora_do_escopo", {}).items():
            print(f"  Fora do escopo ({motivo}): {total}")
    for erro in busca["erros"]:
        print(f"Falha na fonte {erro['fonte']}: {erro['mensagem']}")

    resultados = busca["resultados"]
    if not resultados:
        print("Nenhuma vaga de QA encontrada.")
    for item in resultados:
        vaga = item["vaga"]
        print("\n--- Análise da vaga ---")
        print(f"Cargo: {vaga.titulo}")
        print(f"Empresa: {vaga.empresa}")
        print(f"Classificação: {item.get('classificacao', 'Indisponível')}")
        for origem in item.get("origens", ()):
            print(f"Origem: {origem['fonte']} | {origem.get('url_original') or 'URL indisponível'}")
            if origem.get("url_candidatura"):
                print(f"Candidatura: {origem['url_candidatura']}")
        for rotulo, campo in (
            ("Tecnologias exigidas pela vaga", "tecnologias_exigidas"),
            ("Tecnologias que você possui", "tecnologias_encontradas"),
            ("Tecnologias ausentes no perfil", "tecnologias_ausentes"),
            ("Experiência exigida identificada", "anos_exigidos"),
        ):
            print(f"{rotulo}: {item[campo]}")
        for rotulo, campo in (
            ("Compatibilidade técnica", "compatibilidade_tecnica"),
            ("Compatibilidade com cargo", "compatibilidade_cargo"),
            ("Compatibilidade com modelo de trabalho", "compatibilidade_modelo"),
            ("Compatibilidade geral", "compatibilidade_geral"),
            ("Compatibilidade com experiência", "compatibilidade_experiencia"),
        ):
            print(f"{rotulo}: {item[campo]:.0f}%")

    print("\n=== RANKING DE VAGAS ===")
    classificadas = [item for item in resultados if item["compatibilidade_geral"] >= 60]
    registros = []
    for item in classificadas:
        vaga = item["vaga"]
        registros.append({
            "cargo": vaga.titulo, "empresa": vaga.empresa, "link": vaga.link,
            "fonte": item["fonte"], "chave": item["chave"],
            "classificacao": item.get("classificacao"),
            "metadados": item.get("metadados", {}),
            "oportunidade": item.get("oportunidade", {}),
            "origens": item.get("origens", []),
            **{campo: item[campo] for campo in CAMPOS_RESULTADO},
        })
        print(f"[{item['status']}] {item['compatibilidade_geral']:.0f}% - {vaga.titulo} - {vaga.empresa}")
        print(f"Link: {vaga.link}")

    destino = DATA_DIR / "resultados.json"
    try:
        with bloquear_json(destino):
            gravar_json_atomico(destino, registros, indent=2)
    except ErroPersistencia as erro:
        print(f"Não foi possível salvar os resultados. {erro}")
        return
    print(f"\nResultados salvos em: {destino}")

    novas = [item for item in classificadas if item["status"] == "NOVA"]
    if novas and input("Marcar as vagas novas exportadas como visualizadas? [s/N]: ").strip().lower() == "s":
        try:
            registrar_visualizadas_cli(novas, historico)
        except ErroPersistencia as erro:
            print(f"Não foi possível salvar o histórico. {erro}")
        else:
            print(f"Histórico salvo em: {historico}")


if __name__ == "__main__":
    main()
