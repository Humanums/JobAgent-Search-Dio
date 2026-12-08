
from datetime import date, datetime
import re
import unicodedata
from typing import Any


MESES = {
    "jan": 1, "janeiro": 1,
    "fev": 2, "fevereiro": 2,
    "mar": 3, "marco": 3,
    "abr": 4, "abril": 4,
    "mai": 5, "maio": 5,
    "jun": 6, "junho": 6,
    "jul": 7, "julho": 7,
    "ago": 8, "agosto": 8,
    "set": 9, "setembro": 9,
    "out": 10, "outubro": 10,
    "nov": 11, "novembro": 11,
    "dez": 12, "dezembro": 12,
}

DATAS_ATUAIS = {
    "atual",
    "atualmente",
    "presente",
    "hoje",
    "em andamento",
    "current",
    "present",
    "now",
}


def normalizar_texto(valor: str) -> str:
    texto = unicodedata.normalize("NFD", valor.lower())
    return "".join(
        caractere
        for caractere in texto
        if unicodedata.category(caractere) != "Mn"
    ).strip()


def indice_mes(ano: int, mes: int) -> int:
    return ano * 12 + mes - 1


def converter_data(
    valor: Any,
    referencia: date,
    data_final: bool = False
) -> int | None:

    if valor is None:
        return None

    if isinstance(valor, datetime):
        return indice_mes(valor.year, valor.month)

    if isinstance(valor, date):
        return indice_mes(valor.year, valor.month)

    texto = str(valor).strip()

    if not texto:
        return None

    normalizado = normalizar_texto(texto)

    if data_final and normalizado in DATAS_ATUAIS:
        return indice_mes(referencia.year, referencia.month)

    # Formato ISO: AAAA-MM-DD ou AAAA-MM
    resultado = re.fullmatch(
        r"(\d{4})[-/.](\d{1,2})(?:[-/.]\d{1,2})?",
        texto
    )

    if resultado:
        ano, mes = map(int, resultado.groups())

        if 1 <= mes <= 12:
            return indice_mes(ano, mes)

        return None

    # Formato brasileiro: DD/MM/AAAA
    resultado = re.fullmatch(
        r"(\d{1,2})/(\d{1,2})/(\d{4})",
        texto
    )

    if resultado:
        _, mes, ano = map(int, resultado.groups())

        if 1 <= mes <= 12:
            return indice_mes(ano, mes)

        return None

    # Formato MM/AAAA
    resultado = re.fullmatch(
        r"(\d{1,2})/(\d{4})",
        texto
    )

    if resultado:
        mes, ano = map(int, resultado.groups())

        if 1 <= mes <= 12:
            return indice_mes(ano, mes)

        return None

    # Formato somente AAAA
    resultado = re.fullmatch(r"\d{4}", texto)

    if resultado:
        ano = int(texto)
        mes = 12 if data_final else 1

        return indice_mes(ano, mes)

    # Formato: Janeiro/2021, jan/2021 ou Janeiro de 2021
    separador = r"(?:\s+de)?[\s./-]+"

    resultado = re.fullmatch(
        rf"([a-z]+){separador}(\d{{4}})",
        normalizado
    )

    if resultado:
        nome_mes, ano = resultado.groups()
        mes = MESES.get(nome_mes)

        if mes:
            return indice_mes(int(ano), mes)

    # Formato: 2021 Janeiro
    resultado = re.fullmatch(
        rf"(\d{{4}})[\s./-]+([a-z]+)",
        normalizado
    )

    if resultado:
        ano, nome_mes = resultado.groups()
        mes = MESES.get(nome_mes)

        if mes:
            return indice_mes(int(ano), mes)

    return None


def somar_periodos(intervalos: list[tuple[int, int]]) -> int:
    """
    Soma os meses dos períodos sem duplicar intervalos simultâneos.
    """

    if not intervalos:
        return 0

    intervalos = sorted(intervalos)

    inicio_atual, fim_atual = intervalos[0]
    total = 0

    for inicio, fim in intervalos[1:]:

        if inicio <= fim_atual + 1:
            fim_atual = max(fim_atual, fim)

        else:
            total += fim_atual - inicio_atual + 1
            inicio_atual, fim_atual = inicio, fim

    total += fim_atual - inicio_atual + 1

    return total


def calcular_experiencia(
    perfil: dict,
    data_referencia: date | None = None
) -> dict:

    """
    Calcula a experiência profissional total e em QA.

    Considera:
    - Períodos simultâneos sem duplicidade.
    - Experiências em andamento.
    - Datas com mês/ano ou ano.
    - Classificação explícita de experiência em QA.
    """

    referencia = data_referencia or date.today()

    experiencias = perfil.get("experiencias", [])

    intervalos_total = []
    intervalos_qa = []
    avisos = []

    if not isinstance(experiencias, list):
        experiencias = []
        avisos.append(
            "O campo experiencias não possui formato de lista."
        )

    for posicao, experiencia in enumerate(experiencias, start=1):

        if not isinstance(experiencia, dict):
            avisos.append(
                f"Experiência {posicao}: registro inválido."
            )
            continue

        inicio = converter_data(
            experiencia.get("inicio"),
            referencia
        )

        fim = converter_data(
            experiencia.get("fim"),
            referencia,
            data_final=True
        )

        if inicio is None or fim is None:
            avisos.append(
                f"Experiência {posicao}: datas ausentes ou inválidas."
            )
            continue

        if fim < inicio:
            avisos.append(
                f"Experiência {posicao}: data final anterior à inicial."
            )
            continue

        intervalo = (inicio, fim)

        intervalos_total.append(intervalo)

        if experiencia.get("area_qa") is True:
            intervalos_qa.append(intervalo)

    meses_total = somar_periodos(intervalos_total)
    meses_qa = somar_periodos(intervalos_qa)

    return {
        "experiencia_total_meses": meses_total,
        "experiencia_total_anos": round(meses_total / 12, 2),
        "experiencia_qa_meses": meses_qa,
        "experiencia_qa_anos": round(meses_qa / 12, 2),
        "avisos_calculo_experiencia": avisos
    }


def aplicar_calculo_experiencia(
    perfil: dict,
    data_referencia: date | None = None
) -> dict:

    """
    Retorna uma cópia do perfil com os cálculos atualizados.
    """

    perfil_atualizado = perfil.copy()

    resultado = calcular_experiencia(
        perfil,
        data_referencia
    )

    perfil_atualizado.update(resultado)

    return perfil_atualizado
