# API de inferencia v6

Servicio FastAPI que enruta una PQRS a una de las 35 dependencias y marca si
requiere revisión humana (confianza < 0,6).

## Arranque

Desde la raíz de `svu-ai`, exporta el checkpoint seed 42 una vez y arranca la API con ese bundle.

```bash
.venv/bin/python scripts/export_distilbeto.py v6-distilbeto-seed42-v1
SVU_MODEL_DIR="$PWD/dist/model-bundles/v6-distilbeto-seed42-v1" make api
```

Si ya tienes el bundle exportado, puedes arrancar la API apuntando `SVU_MODEL_DIR` a su carpeta.

Documentación interactiva: `http://localhost:8000/docs`.

## Endpoints

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/health` | Estado y versión del modelo cargado. Devuelve HTTP 503 si el bundle no se puede cargar |
| GET | `/models` | Modelo y semilla del bundle configurado. Sin `SVU_MODEL_DIR`, enumera los checkpoints locales |
| POST | `/predict` | Una PQRS → oficina, confianza, top-3, requiere_revision |
| POST | `/predict/batch` | Lote de hasta 100 PQRS |
| GET | `/metrics/{modelo}` | Métricas reales registradas por modelo |

Claves válidas de `{modelo}`: `rnn`, `lstm`, `gru`, `distilbert`, `distilbeto`,
`albeto`. `/predict` y `/predict/batch` usan el bundle de `SVU_MODEL_DIR` y reportan su versión en `version_modelo`.

## Ejemplo

```bash
curl -X POST http://localhost:8000/predict \
  -H 'Content-Type: application/json' \
  -d '{"titulo":"Cancelación de matrícula","descripcion":"Solicito cancelar la matrícula del semestre 2026-2."}'
```

```json
{
  "oficina": "Registro y Control Académico",
  "confianza": 0.87,
  "top3": [
    {"oficina": "Registro y Control Académico", "probabilidad": 0.87},
    {"oficina": "Admisiones", "probabilidad": 0.06},
    {"oficina": "Ventanilla Única", "probabilidad": 0.03}
  ],
  "requiere_revision": false,
  "version_modelo": "v6-distilbeto-seed42-v1"
}
```

## Privacidad

- No se registra el texto de entrada en logs.
- Límite de 20.000 caracteres por PQRS y 100 ítems por lote.
- El corpus anonimizado no se publica; solo métricas agregadas.

## Pruebas

```bash
make test
```
