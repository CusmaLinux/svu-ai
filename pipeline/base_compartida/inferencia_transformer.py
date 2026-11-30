"""Inferencia compartida entre el entrenamiento y la API."""

import numpy as np
import torch

import config
import preprocessing


def crear_funcion_predecir(modelo, tokenizer, dispositivo):
    def predecir(textos):
        modelo.eval()
        textos_limpios = [preprocessing.limpiar_transformer(t) for t in textos]

        probabilidades = []
        tamano_lote = config.TRANSFORMER["batch_size"]
        with torch.no_grad():
            for i in range(0, len(textos_limpios), tamano_lote):
                lote = textos_limpios[i:i + tamano_lote]
                codificado = tokenizer(lote, truncation=True,
                                       padding="max_length",
                                       max_length=config.MAX_LONGITUD_TRANSFORMER,
                                       return_tensors="pt")
                salida = modelo(
                    input_ids=codificado["input_ids"].to(dispositivo),
                    attention_mask=codificado["attention_mask"].to(dispositivo))
                probabilidades.append(
                    torch.softmax(salida.logits, dim=1).cpu().numpy())

        probabilidades = np.vstack(probabilidades)
        return probabilidades.argmax(axis=1), probabilidades

    return predecir
