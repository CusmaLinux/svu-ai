## Why

Deploy PQRS inference on the existing Docker VM whenever a deployment release is published. Train and evaluate separately, and ship only the selected DistilBETO model and the FastAPI runtime.

## What Changes

- Export a versioned, self-contained DistilBETO inference bundle. Use seed 42 for the initial release to match the API's current behavior.
- Add local bundle loading and readiness to FastAPI, plus a CPU inference Docker image.
- Add a release deployment job for a private operations repository. The job downloads missing model assets to the VM and starts the pinned API and model pair.
- Document first deployment, model updates, and manual rollback.

## Capabilities

### New Capabilities

- `distilbeto-api-deployment`: Offline DistilBETO inference and automated release deployment on the Docker VM.

### Modified Capabilities

None.

## Impact

Application, training, and shared inference code stay in `svu-ai`. A private deployment repo owns release manifests, model assets, and access to the VPN-connected runner. Production inference uses the existing prediction endpoints and selects one DistilBETO bundle per release.
