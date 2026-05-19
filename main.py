"""API de detección de plagio — Repositorio OMIE.

Recibe rutas a archivos PDF y devuelve el porcentaje de similitud máximo
encontrado contra una lista de proyectos a comparar.
"""
import os

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.servicio_plagio import analizar


app = FastAPI(
    title="API Plagio OMIE",
    description="Comparación de similitud entre proyectos de grado (PDF)",
    version="1.1.0",
)


class DocumentoComparar(BaseModel):
    proyecto_id: int
    titulo: str = ""
    ruta_pdf: str


class SolicitudAnalisis(BaseModel):
    proyecto_id: int
    ruta_objetivo: str
    comparaciones: list[DocumentoComparar] = Field(default_factory=list)
    umbral: float = 0.35


class CoincidenciaDto(BaseModel):
    proyecto_id: int
    titulo: str
    porcentaje: float
    fragmento: str


class RespuestaAnalisis(BaseModel):
    proyecto_id: int
    porcentaje_maximo: float
    coincidencias: list[CoincidenciaDto]


@app.get("/")
def inicio():
    return {
        "servicio": "API Plagio OMIE",
        "version": "1.1.0",
        "estado": "activo",
    }


@app.get("/salud")
def salud():
    return {"ok": True}


@app.post("/api/plagio/analizar", response_model=RespuestaAnalisis)
def analizar_plagio(solicitud: SolicitudAnalisis):
    if not os.path.isfile(solicitud.ruta_objetivo):
        raise HTTPException(
            status_code=400,
            detail=f"No se encontró el PDF del proyecto objetivo: {solicitud.ruta_objetivo}",
        )

    comparaciones = [
        {
            "proyecto_id": d.proyecto_id,
            "titulo": d.titulo,
            "ruta_pdf": d.ruta_pdf,
        }
        for d in solicitud.comparaciones
        if d.ruta_pdf and os.path.isfile(d.ruta_pdf)
    ]

    resultado = analizar(
        solicitud.proyecto_id,
        solicitud.ruta_objetivo,
        comparaciones,
        solicitud.umbral,
    )

    return RespuestaAnalisis(
        proyecto_id=resultado.proyecto_id,
        porcentaje_maximo=resultado.porcentaje_maximo,
        coincidencias=[
            CoincidenciaDto(
                proyecto_id=c.proyecto_id,
                titulo=c.titulo,
                porcentaje=c.porcentaje,
                fragmento=c.fragmento,
            )
            for c in resultado.coincidencias
        ],
    )
