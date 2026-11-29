## Context

`CusmaLinux/svu-ai` is public. The VPN-accessible VM hosts Docker and the self-hosted runner. DistilBETO seed 42 is the initial model. The API loads a versioned inference bundle from disk.

## Goals / Non-Goals

**Goals**

- Publish a private deployment release and automatically run its pinned API and DistilBETO version.
- Stage a missing bundle automatically on the first deploy and reuse it on API-only releases.
- Deploy with one runner, one Docker host, and a simple manual rollback.

**Non-goals**

- Automatic retraining, additional model families in production, paid storage, a container registry, and zero-downtime rollout.

## Decisions

- Keep the API and Docker build inputs in `svu-ai`. Store the deployment workflow, manifests, and model release assets in the private `CusmaLinux/svu-ai-deploy` repository. The release workflow targets `self-hosted` on the VM. Publishing a stable private deployment release triggers deployment.
- Check out the private release tag and read a manifest containing the public source commit SHA, model version, model asset release tag, exact asset name, and SHA-256 of the archive. A new model asset may be attached to the same draft release. An API-only release references the earlier asset. The same-repository workflow token uses `contents: read` for private assets.
- The training operator exports a bundle with the fine-tuned weights, model configuration, tokenizer, exact training label mapping, and model release ID. The runner downloads a pinned private asset into a temporary path, validates its digest and contents, then stages it atomically under a versioned directory on the VM, such as `/srv/svu-ai/models/<model-version>/`. Check cached bundle identity against the manifest before reuse. Never overwrite the active bundle in place.
- Build the CPU inference image locally on the VM from the pinned source commit. Use a read-only bind mount and `SVU_MODEL_DIR`. Keep runtime dependencies pinned and exclude the corpus, checkpoints, notebooks, and training tools from the build inputs. The production image must load the bundle with networking disabled. Preserve the request and response shape of both prediction endpoints. Check readiness and send a synthetic prediction that validates the reported model version.
- Deploy on the VM with the local runner. Bind the API to `127.0.0.1:8000` for clients on the same host. Serialize deployments and verify the bundle and image before replacing the current container. Retain the previous container and its model bundle for rollback.

## Risks / Trade-offs

- A single container replacement can cause brief downtime. The initial run has no previous pair.
- Docker access under the runner account, persistent storage permissions, and the end-to-end smoke test still need verification on the VM.
- Publishing a release is an operator action. Copying the model to the VM and deploying after publication are automatic. A first live release requires the VM administrator's setup and an authorized release operator.

## Model review

Compare a retrained candidate and the deployed model on the same held-out anonymized PQRS set. Review macro F1, per-office recall, and high-confidence misroutes before approving a model release.
