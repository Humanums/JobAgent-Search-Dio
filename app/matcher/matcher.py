import re
def analisar_tecnologias(tecnologias_perfil, catalogo_tecnologias, descricao_vaga):
    tecnologias_vaga = []
    tecnologias_encontradas = []
    tecnologias_ausentes = []

    for tecnologia in catalogo_tecnologias:
        texto = descricao_vaga.lower()
        termo = tecnologia.lower()

        if termo in texto:
            if termo == "java" and "javascript" in texto:
                continue

            tecnologias_vaga.append(tecnologia)

    for tecnologia in tecnologias_vaga:
        if tecnologia.lower() in [item.lower() for item in tecnologias_perfil]:
            tecnologias_encontradas.append(tecnologia)
        else:
            tecnologias_ausentes.append(tecnologia)

    total_requisitos = len(tecnologias_vaga)

    if total_requisitos > 0:
        percentual_tecnico = (len(tecnologias_encontradas) / total_requisitos) * 100
    else:
        percentual_tecnico = 0

    return (
        tecnologias_vaga,
        tecnologias_encontradas,
        tecnologias_ausentes,
        percentual_tecnico,
    )

def analisar_cargo(cargos_perfil, titulo_vaga):
    titulo = titulo_vaga.lower().replace(" de ", " ")

    for cargo in cargos_perfil:
        cargo_normalizado = cargo.lower().replace(" de ", " ")

        if cargo_normalizado in titulo:
            return 100

    termos_equivalentes = [
        "qa analyst",
        "qa automation",
        "automation qa",
        "quality assurance engineer",
        "quality assurance analyst",
        "software tester",
        "automation tester",
        "test engineer",
        "test automation",
        "analista testes"
    ]

    if any(termo in titulo for termo in termos_equivalentes):
        return 100

    return 0

def analisar_modelo_trabalho(modelo_perfil, modelo_vaga):
    if modelo_perfil.lower() == modelo_vaga.lower():
        return 100

    return 0

def calcular_compatibilidade_geral(
    percentual_tecnico,
    percentual_cargo,
    percentual_modelo,
    percentual_experiencia
):
    compatibilidade_geral = (
    percentual_tecnico * 0.50
    + percentual_cargo * 0.20   
    + percentual_modelo * 0.10
    + percentual_experiencia * 0.20
)
    return compatibilidade_geral

def analisar_experiencia(anos_perfil, anos_exigidos):
    if anos_perfil >= anos_exigidos:
        return 100

    return (anos_perfil / anos_exigidos) * 100

def extrair_anos_experiencia(descricao_vaga):
    texto = descricao_vaga.lower()

    padroes = [
        r"(\d+)\+?\s*years? of experience",
        r"at least\s+(\d+)\s*years?",
        r"minimum of\s+(\d+)\s*years?",
        r"minimum\s+(\d+)\s*years?",
        r"(\d+)\+?\s*anos? de experi[eê]ncia",
        r"pelo menos\s+(\d+)\s*anos?",
        r"m[ií]nimo de\s+(\d+)\s*anos?",
        r"experi[eê]ncia m[ií]nima de\s+(\d+)\s*anos?"
    ]

    for padrao in padroes:
        resultados = re.findall(padrao, texto)

        for resultado in resultados:
            anos = int(resultado)

            if 0 < anos <= 15:
                return anos

    return 0
