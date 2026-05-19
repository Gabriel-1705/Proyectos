"""Detección de similitud entre proyectos PDF (Repositorio OMIE).

Implementación ligera basada en n-gramas de palabras y coeficiente de Jaccard.
No requiere modelos de IA pesados, por lo que arranca en segundos y se puede
ejecutar en cualquier máquina con Python sin GPU.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from pypdf import PdfReader


@dataclass
class Coincidencia:
    proyecto_id: int
    titulo: str
    porcentaje: float
    fragmento: str


@dataclass
class ResultadoAnalisis:
    proyecto_id: int
    porcentaje_maximo: float
    coincidencias: list[Coincidencia]


_PALABRAS_VACIAS = {
    "de", "la", "el", "en", "y", "a", "los", "del", "se", "las", "por",
    "un", "para", "con", "no", "una", "su", "al", "lo", "como", "más",
    "pero", "sus", "le", "ya", "o", "este", "sí", "porque", "esta", "entre",
    "cuando", "muy", "sin", "sobre", "también", "me", "hasta", "hay",
    "donde", "quien", "desde", "todo", "nos", "durante", "todos", "uno",
    "les", "ni", "contra", "otros", "ese", "eso", "ante", "ellos", "e",
    "esto", "mí", "antes", "algunos", "qué", "unos", "yo", "otro", "otras",
    "otra", "él", "tanto", "esa", "estos", "mucho", "quienes", "nada",
    "muchos", "cual", "poco", "ella", "estar", "estas", "algunas", "algo",
    "nosotros", "the", "of", "and", "to", "in", "is", "that", "for",
    "it", "as", "on", "by", "with", "this", "are", "be", "an",
}


def normalizar_texto(texto: str) -> str:
    texto = texto.lower()
    texto = re.sub(r"[^a-záéíóúñü0-9 ]", " ", texto)
    texto = re.sub(r"\s+", " ", texto)
    return texto.strip()


def extraer_texto_pdf(ruta: str, max_caracteres: int = 80000) -> str:
    try:
        lector = PdfReader(ruta)
    except Exception:
        return ""

    partes: list[str] = []
    total = 0
    for pagina in lector.pages:
        try:
            texto = pagina.extract_text() or ""
        except Exception:
            continue
        partes.append(texto)
        total += len(texto)
        if total >= max_caracteres:
            break
    return normalizar_texto(" ".join(partes)[:max_caracteres])


def tokenizar(texto: str) -> list[str]:
    return [p for p in texto.split() if p and p not in _PALABRAS_VACIAS and len(p) > 2]


def construir_ngramas(palabras: list[str], n: int = 3) -> set[str]:
    if len(palabras) < n:
        return set(palabras)
    return {" ".join(palabras[i:i + n]) for i in range(len(palabras) - n + 1)}


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    return inter / union if union else 0.0


def fragmento_comun(palabras_a: list[str], palabras_b: list[str],
                    longitud: int = 220) -> str:
    set_b3 = construir_ngramas(palabras_b, 3)
    mejor = ""
    i = 0
    while i < len(palabras_a) - 3:
        tri = " ".join(palabras_a[i:i + 3])
        if tri in set_b3:
            j = i + 3
            while j < len(palabras_a):
                ngrama = " ".join(palabras_a[i:j + 1])
                if ngrama in " ".join(palabras_b):
                    j += 1
                else:
                    break
            frase = " ".join(palabras_a[i:j])
            if len(frase) > len(mejor):
                mejor = frase
            i = j
        else:
            i += 1
    if mejor:
        return mejor[:longitud]
    return (" ".join(palabras_a[:40]))[:longitud]


def analizar(
    proyecto_id: int,
    ruta_objetivo: str,
    comparaciones: list[dict],
    umbral: float = 0.35,
) -> ResultadoAnalisis:
    texto_objetivo = extraer_texto_pdf(ruta_objetivo)
    if len(texto_objetivo) < 80:
        return ResultadoAnalisis(proyecto_id, 0.0, [])

    palabras_obj = tokenizar(texto_objetivo)
    ngramas_obj = construir_ngramas(palabras_obj, 3)

    coincidencias: list[Coincidencia] = []
    umbral_pct = umbral * 100

    for item in comparaciones:
        try:
            otro_id = int(item["proyecto_id"])
        except (ValueError, KeyError):
            continue
        if otro_id == proyecto_id:
            continue

        ruta = item.get("ruta_pdf") or ""
        if not ruta:
            continue

        texto_otro = extraer_texto_pdf(ruta)
        if len(texto_otro) < 80:
            continue

        palabras_otro = tokenizar(texto_otro)
        ngramas_otro = construir_ngramas(palabras_otro, 3)

        similitud = jaccard(ngramas_obj, ngramas_otro)
        porcentaje = round(similitud * 100, 2)

        if porcentaje >= umbral_pct:
            coincidencias.append(
                Coincidencia(
                    proyecto_id=otro_id,
                    titulo=item.get("titulo", f"Proyecto {otro_id}"),
                    porcentaje=porcentaje,
                    fragmento=fragmento_comun(palabras_obj, palabras_otro),
                )
            )

    coincidencias.sort(key=lambda c: c.porcentaje, reverse=True)
    maximo = coincidencias[0].porcentaje if coincidencias else 0.0
    return ResultadoAnalisis(proyecto_id, maximo, coincidencias)
