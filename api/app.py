# -*- coding: utf-8 -*-
"""
api/app.py — Servicio de inferencia v6 (P11)
============================================
FastAPI + Uvicorn. Expone el modelo entrenado con umbral de revisión humana.

Endpoints:
    GET  /health
    GET  /models
    POST /predict
    POST /predict/batch
    GET  /metrics/{modelo}

Privacidad: el texto de entrada NO se registra en logs.

Arranque:
    uvicorn api.app:app --host 0.0.0.0 --port 8000
"""
from __future__ import annotations

import json
import logging
import os
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import torch
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from api.bundle import load_bundle

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "pipeline" / "base_compartida"))

import config  # noqa: E402
import preprocessing  # noqa: E402
from inferencia_transformer import crear_funcion_predecir  # noqa: E402

logger = logging.getLogger(__name__)

CLASICOS = {"rnn", "lstm", "gru"}
TRANSFORMERS = {"distilbert", "distilbeto", "albeto"}
NOMBRES = {"rnn": "RNN", "lstm": "LSTM", "gru": "GRU",
           "distilbert": "DistilBERT", "distilbeto": "DistilBETO", "albeto": "ALBETO"}
MAX_TEXTO = 20000


class PQRSIn(BaseModel):
    titulo: str = Field(default="", max_length=500)
    descripcion: str = Field(min_length=1, max_length=MAX_TEXTO)


class PQRSBatchIn(BaseModel):
    items: list[PQRSIn] = Field(min_length=1, max_length=100)


app = FastAPI(title="SVU AI · Clasificador PQRS v6", version="1.0.0")


class ModeloNoDisponible(Exception):
    pass


@lru_cache(maxsize=1)
def _cargar_bundle(directorio: str):
    metadata, etiquetas, modelo, tokenizer = load_bundle(Path(directorio))
    return {"clave": metadata["model"], "semilla": metadata["seed"],
            "version": metadata["version"], "etiquetas": etiquetas,
            "predecir": crear_funcion_predecir(modelo, tokenizer, torch.device("cpu"))}


def cargar_modelo():
    directorio = os.environ.get("SVU_MODEL_DIR")
    if not directorio:
        raise ModeloNoDisponible("SVU_MODEL_DIR no está configurado")
    try:
        return _cargar_bundle(directorio)
    except Exception as error:
        logger.exception("No se pudo cargar el bundle DistilBETO")
        raise ModeloNoDisponible("No se pudo cargar el modelo") from error


def _predecir(items: list[PQRSIn]):
    paquete = cargar_modelo()
    etiquetas = paquete["etiquetas"]
    textos = [preprocessing.construir_texto_entrada(i.titulo, i.descripcion)
              for i in items]
    _, probs = paquete["predecir"](textos)
    probs = np.asarray(probs)
    resultados = []
    for fila in probs:
        orden = np.argsort(-fila)[:3]
        confianza = float(fila[orden[0]])
        resultados.append({
            "oficina": etiquetas[int(orden[0])],
            "confianza": confianza,
            "top3": [{"oficina": etiquetas[int(i)],
                      "probabilidad": float(fila[i])} for i in orden],
            "requiere_revision": bool(confianza < config.UMBRAL_CONFIANZA),
            "version_modelo": paquete["version"],
        })
    return resultados


@app.get("/health")
def health():
    try:
        p = cargar_modelo()
        return {"status": "ok", "version_modelo": p["version"],
                "modelo": NOMBRES[p["clave"]], "semilla": p["semilla"],
                "umbral_revision": config.UMBRAL_CONFIANZA}
    except ModeloNoDisponible as error:
        return JSONResponse(status_code=503, content={
            "status": "degradado", "detalle": str(error),
            "umbral_revision": config.UMBRAL_CONFIANZA,
        })


@app.get("/models")
def models():
    if os.environ.get("SVU_MODEL_DIR"):
        try:
            paquete = cargar_modelo()
        except ModeloNoDisponible:
            return {"modelos": []}
        return {"modelos": [{"modelo": NOMBRES[paquete["clave"]],
                            "clave": paquete["clave"], "semilla": paquete["semilla"]}]}
    disponibles = []
    for clave in list(CLASICOS) + list(TRANSFORMERS):
        for semilla in (42, 1337, 2026):
            ruta = Path(config.RUTA_MODELOS) / clave / f"seed_{semilla}" / "modelo.pt"
            if ruta.exists():
                disponibles.append({"modelo": NOMBRES[clave], "clave": clave,
                                    "semilla": semilla})
    return {"modelos": disponibles}


@app.post("/predict")
def predict(item: PQRSIn):
    try:
        return _predecir([item])[0]
    except ModeloNoDisponible as e:
        raise HTTPException(status_code=503, detail=str(e))


@app.post("/predict/batch")
def predict_batch(lote: PQRSBatchIn):
    try:
        return {"resultados": _predecir(lote.items)}
    except ModeloNoDisponible as e:
        raise HTTPException(status_code=503, detail=str(e))


@app.get("/metrics/{modelo}")
def metrics(modelo: str):
    if modelo not in list(CLASICOS) + list(TRANSFORMERS):
        raise HTTPException(status_code=404, detail="Modelo desconocido")
    ruta = Path(config.RUTA_RESULTADOS) / "real" / f"{modelo}_metricas_reales.json"
    if not ruta.exists():
        raise HTTPException(status_code=404, detail="Métricas no disponibles")
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)
