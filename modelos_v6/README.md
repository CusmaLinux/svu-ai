# modelos_v6 — checkpoints entrenados (NO incluidos)

Los 18 checkpoints (6 modelos × 3 semillas) pesan ~2,5 GB y no se versionan en
Git por defecto.

## Estructura esperada

```
modelos_v6/
├── rnn/seed_{42,1337,2026}/modelo.pt + vocabulario_v6.json
├── lstm/seed_{42,1337,2026}/modelo.pt + vocabulario_v6.json
├── gru/seed_{42,1337,2026}/modelo.pt + vocabulario_v6.json
├── distilbert/seed_{42,1337,2026}/modelo.pt
├── distilbeto/seed_{42,1337,2026}/modelo.pt
└── albeto/seed_{42,1337,2026}/modelo.pt
```

## Cómo obtenerlos

1. **Reentrenar** con el corpus incluido (recomendado para reproducibilidad):
   ```bash
   make train
   ```
2. **Restaurar** desde un backup, un release de GitHub o Git LFS, copiándolos en
   la ruta exacta de arriba.
3. Los resultados de `resultados_v6*/` ya están incluidos: no necesitas los
   modelos para leer métricas, informes, matrices ni predicciones.
