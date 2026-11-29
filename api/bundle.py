"""Load the exported DistilBETO bundle on the CPU."""
from __future__ import annotations

import json
import re
from pathlib import Path

import torch
from safetensors.torch import load_file
from transformers import AutoTokenizer, DistilBertConfig, DistilBertForSequenceClassification

VERSION_PATTERN = r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}"


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_bundle(directory: Path):
    metadata = read_json(directory / "bundle.json")
    version = metadata["version"]
    if (metadata["format"] != 1 or metadata["model"] != "distilbeto"
            or not re.fullmatch(VERSION_PATTERN, version)
            or type(metadata["seed"]) is not int):
        raise ValueError("Metadatos del modelo inválidos")

    labels = read_json(directory / "label_map.json")
    if (not isinstance(labels, dict) or len(labels) < 3
            or any(not label or type(index) is not int for label, index in labels.items())
            or set(labels.values()) != set(range(len(labels)))):
        raise ValueError("Mapa de etiquetas inválido")
    id_to_label = {index: label for label, index in labels.items()}
    config = DistilBertConfig.from_pretrained(directory, local_files_only=True)
    if config.id2label != id_to_label or config.label2id != labels:
        raise ValueError("Las etiquetas no coinciden con la configuración del modelo")

    # Strict loading rejects missing weights instead of initializing a classifier.
    with torch.device("meta"):
        model = DistilBertForSequenceClassification(config)
    model.load_state_dict(load_file(directory / "model.safetensors"), strict=True, assign=True)
    tokenizer = AutoTokenizer.from_pretrained(directory, local_files_only=True)
    if len(tokenizer) != config.vocab_size:
        raise ValueError("El vocabulario no coincide con la configuración del modelo")
    return metadata, id_to_label, model.eval(), tokenizer
