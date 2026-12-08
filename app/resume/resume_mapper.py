
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai

from app.resume.experience_calculator import (
    aplicar_calculo_experiencia
)

load_dotenv()

MODEL_NAME = "gemini-3.1-flash-lite"


def mapear_curriculo(texto_curriculo: str) -> dict:

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY não encontrada. "
            "Configure a chave no arquivo .env."
        )

    if not texto_curriculo or not texto_curriculo.strip():
        raise ValueError("O conteúdo do currículo está vazio.")

    client = genai.Client(api_key=api_key)

    prompt = f"""
Você é um especialista em recrutamento de profissionais
de tecnologia e Quality Assurance.

Analise o currículo e retorne SOMENTE JSON válido.

Utilize exatamente esta estrutura:

{{
    "nome": "",
    "cargos_alvo": [],
    "senioridade": "",
    "experiencia_total_anos": 0,
    "experiencia_qa_anos": 0,
    "experiencias": [
        {{
            "empresa": "",
            "cargo": "",
            "inicio": "",
            "fim": "",
            "area_qa": false
        }}
    ],
    "tecnologias": [],
    "competencias": [],
    "idiomas": [],
    "formacao": [],
    "certificacoes": [],
    "modelo_trabalho": ""
}}

REGRAS:

- Não invente informações.
- Considere somente informações presentes no currículo.
- Normalize nomes de tecnologias.
- Separe tecnologias de competências.
- Não calcule experiência total nem experiência QA.
- Mantenha esses dois campos com valor zero.
- Registre cada experiência profissional identificada.
- Utilize as datas conforme apresentadas no currículo.
- Marque area_qa como true somente quando houver
  relação explícita com QA, testes ou qualidade.
- Não invente datas ou períodos.
- Para dados ausentes, utilize valores vazios.

CURRÍCULO:

{texto_curriculo}
"""

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt
    )

    resposta = (response.text or "").strip()

    if resposta.startswith("```"):
        resposta = resposta.split("\n", 1)[-1]

    if resposta.endswith("```"):
        resposta = resposta[:-3].strip()

    try:
        perfil = json.loads(resposta)
    except json.JSONDecodeError as erro:
        raise ValueError(
            "O Gemini retornou um JSON inválido."
        ) from erro

    if not isinstance(perfil, dict):
        raise ValueError(
            "O perfil retornado não possui formato de objeto."
        )

    perfil.setdefault("experiencias", [])

    # Cálculo determinístico da experiência profissional.
    perfil = aplicar_calculo_experiencia(perfil)

    return perfil


def salvar_perfil(
    perfil: dict,
    caminho_arquivo: str = "data/profile_curriculo.json"
) -> None:

    caminho = Path(caminho_arquivo)

    caminho.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with caminho.open(
        "w",
        encoding="utf-8"
    ) as arquivo:

        json.dump(
            perfil,
            arquivo,
            ensure_ascii=False,
            indent=4
        )
