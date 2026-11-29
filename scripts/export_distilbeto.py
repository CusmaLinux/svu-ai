"""Export a versioned DistilBETO bundle from an existing training checkpoint."""
from __future__ import annotations

import argparse
import json
import re
import sys
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory

import torch
from transformers import AutoTokenizer, DistilBertConfig, DistilBertForSequenceClassification

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "pipeline" / "base_compartida")]

import config  # noqa: E402
from api.bundle import VERSION_PATTERN  # noqa: E402
from label_encoder import CodificadorOficinas  # noqa: E402

BASE_MODEL = config.MODELOS_HF["distilbeto"]
BASE_REVISION = "8b0f77825ae49a0d099bf5e3aea8da71f6c0851f"


def write_json(path: Path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version")
    parser.add_argument("--seed", default=42, type=int)
    parser.add_argument("--checkpoint", type=Path)
    parser.add_argument("--train", type=Path, default=Path(config.RUTA_TRAIN))
    parser.add_argument("--label-map", type=Path, default=Path(config.RUTA_LABEL_MAP))
    parser.add_argument("--output", type=Path, default=ROOT / "dist" / "model-bundles")
    args = parser.parse_args()
    if not re.fullmatch(VERSION_PATTERN, args.version):
        parser.error("invalid bundle version")

    checkpoint = args.checkpoint or Path(config.RUTA_MODELOS) / "distilbeto" / f"seed_{args.seed}" / "modelo.pt"
    bundle = args.output / args.version
    archive = args.output / f"{args.version}.tar.gz"
    if bundle.exists() or archive.exists():
        parser.error("bundle version already exists in the output directory")

    encoder = CodificadorOficinas().ajustar(args.train)
    if encoder.oficina_a_id != json.loads(args.label_map.read_text(encoding="utf-8")):
        parser.error("saved label map does not match the training split")
    model_config = DistilBertConfig.from_pretrained(BASE_MODEL, revision=BASE_REVISION)
    model_config.id2label = encoder.id_a_oficina
    model_config.label2id = encoder.oficina_a_id
    with torch.device("meta"):
        model = DistilBertForSequenceClassification(model_config)
    model.load_state_dict(torch.load(checkpoint, map_location="cpu", weights_only=True),
                          strict=True, assign=True)
    tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL, revision=BASE_REVISION)

    args.output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=args.output) as staging:
        staging = Path(staging)
        files = staging / "bundle"
        model.save_pretrained(files)
        tokenizer.save_pretrained(files)
        write_json(files / "label_map.json", encoder.oficina_a_id)
        write_json(files / "bundle.json", {"format": 1, "model": "distilbeto", "version": args.version,
                                           "seed": args.seed, "base_model": BASE_MODEL,
                                           "base_revision": BASE_REVISION})
        staged_archive = staging / archive.name
        with tarfile.open(staged_archive, "w:gz") as output:
            for path in sorted(files.iterdir()):
                path.chmod(0o644)
                output.add(path, arcname=path.name)
        files.rename(bundle)
        staged_archive.rename(archive)
    print(archive)


if __name__ == "__main__":
    main()
