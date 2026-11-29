"""Check readiness and run synthetic inference against the container."""
import argparse
import json
import math
import time
from urllib.error import URLError
from urllib.request import Request, urlopen

PQRS = {"titulo": "Consulta de matrícula", "descripcion": "¿Cuándo se abre la matrícula?"}


def request(base_url, path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    with urlopen(Request(base_url + path, data=data, headers={"Content-Type": "application/json"}),
                 timeout=120) as response:
        return json.load(response)


def verify_prediction(prediction, version):
    if (prediction.get("version_modelo") != version or not prediction.get("oficina")
            or len(prediction.get("top3", [])) != 3
            or not 0 <= prediction["confianza"] <= 1
            or type(prediction.get("requiere_revision")) is not bool):
        raise ValueError(f"Invalid prediction for model {version}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version")
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--batch", action="store_true")
    args = parser.parse_args()

    for attempt in range(30):
        try:
            health = request(args.url, "/health")
            break
        except URLError:
            if attempt == 29:
                raise
            time.sleep(2)
    if health.get("status") != "ok" or health.get("version_modelo") != args.version:
        raise ValueError(f"Health check returned an unexpected model for {args.version}")
    single = request(args.url, "/predict", PQRS)
    verify_prediction(single, args.version)
    if args.batch:
        predictions = request(args.url, "/predict/batch", {"items": [PQRS, PQRS]})["resultados"]
        if len(predictions) != 2:
            raise ValueError("Unexpected batch size")
        for prediction in predictions:
            verify_prediction(prediction, args.version)
            if prediction["oficina"] != single["oficina"] or not math.isclose(
                    prediction["confianza"], single["confianza"], abs_tol=1e-5):
                raise ValueError("Batch prediction differs from single prediction")
    print(f"Smoke test passed for {args.version}")


if __name__ == "__main__":
    main()
