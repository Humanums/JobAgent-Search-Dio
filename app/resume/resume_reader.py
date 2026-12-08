from pathlib import Path

from docx import Document
from pypdf import PdfReader


def ler_txt(caminho: Path) -> str:
    return caminho.read_text(
        encoding="utf-8"
    ).strip()


def ler_pdf(caminho: Path) -> str:
    reader = PdfReader(str(caminho))

    paginas = []

    for pagina in reader.pages:
        texto = pagina.extract_text()

        if texto:
            paginas.append(texto)

    return "\n".join(paginas).strip()


def ler_docx(caminho: Path) -> str:
    documento = Document(str(caminho))

    paragrafos = [
        paragrafo.text
        for paragrafo in documento.paragraphs
        if paragrafo.text.strip()
    ]

    return "\n".join(paragrafos).strip()


def extrair_texto_curriculo(caminho_arquivo: str) -> str:
    caminho = Path(caminho_arquivo)

    if not caminho.exists():
        raise FileNotFoundError(
            f"Currículo não encontrado: {caminho}"
        )

    extensao = caminho.suffix.lower()

    if extensao == ".txt":
        texto = ler_txt(caminho)

    elif extensao == ".pdf":
        texto = ler_pdf(caminho)

    elif extensao == ".docx":
        texto = ler_docx(caminho)

    else:
        raise ValueError(
            "Formato não suportado. Utilize PDF, DOCX ou TXT."
        )

    if not texto:
        raise ValueError(
            "Não foi possível extrair texto do currículo."
        )

    return texto