## 1. Export and serve DistilBETO

[GitHub issue #7](https://github.com/CusmaLinux/svu-ai/issues/7)

- [x] 1.1 Export the seed-42 checkpoint as a versioned bundle with local tokenizer and configuration, exact label mapping, and release metadata.
- [x] 1.2 Load the bundle using `SVU_MODEL_DIR` without reading the training CSV or downloading from Hugging Face. Verify offline single and batch predictions, the bundle version in health and prediction responses, and HTTP 503 from `/health` if the model cannot load.
- [x] 1.3 Add a root `.gitignore` for generated checkpoints and exported bundles. Preserve the tracked `modelos_v6/README.md` and verify the ignore rules against a real checkpoint path.

## 2. Package FastAPI

[GitHub issue #5](https://github.com/CusmaLinux/svu-ai/issues/5)

- [ ] 2.1 Add the inference Dockerfile, runtime dependency set, and build exclusions. Verify that the image has no checkpoints or training corpus.
- [ ] 2.2 Build and run the image with the seed-42 bundle mounted read-only. Exercise readiness and prediction.

## 3. Deploy from a private GitHub Release

[GitHub issue #6](https://github.com/CusmaLinux/svu-ai/issues/6)

- [x] 3.1 Implement the manifest, automatic asset staging and reuse, serialized stable-release workflow, Docker deployment, and prediction check. Keep private deployment workflow code in the private operations repo, or prepare its template in source control if the ops repo has not been provisioned.
- [ ] 3.2 Document environment preparation, first release, an API-only update, a model update, and rollback. Verify the release flow on a disposable target before the operator publishes a production deployment release.
- [x] 3.3 Document manual review of retrained candidates against the deployed version on a held-out real PQRS set before publishing a model update.

## Verification notes

- The seed-42 inference bundle is `v6-distilbeto-seed42-v1`. Its 35 class IDs match both the training split and the saved label map. Generated weights and bundles are ignored by Git. Exported tensors match the training checkpoint exactly.
- With outbound socket connections blocked, the API returned versioned HTTP 200 responses for readiness and single and batch prediction. Missing and corrupt bundles yielded HTTP 503. A 100-item batch also matched single inference.
- Strict OpenSpec validation passed using the cached CLI after npm DNS resolution failed.
- The Dockerfile and build allowlist are implemented. Docker on the workstation denied access to its daemon socket, so image inspection, container smoke tests, and disposable VM rollout remain pending.
- Real-archive staging, reuse with the archive absent, bad archive checksum rejection, and cached file tamper detection passed with a temporary model root. Production release publication and the VM smoke test require a verified runner and access to the Docker VM.
