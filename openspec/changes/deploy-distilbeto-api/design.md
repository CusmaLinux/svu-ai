## Context

`CusmaLinux/svu-ai` is public. The Docker VM is VPN-accessible and has 500 GB of dedicated disk. The API predicts with DistilBETO seed 42. The current checkout has that checkpoint (269,431,158 bytes). The existing runtime reconstructs labels from a CSV and resolves Hugging Face files at runtime. Changes here cover deployment planning. Implementation belongs in the new session.

## Goals / Non-Goals

**Goals**

- Publish a private deployment release and automatically run its pinned API and DistilBETO version.
- Stage a missing bundle automatically on the first deploy and reuse it on API-only releases.
- Deploy with one runner, one Docker host, and a simple manual rollback.

**Non-goals**

- Automatic retraining, additional model families in production, paid storage, a container registry, and zero-downtime rollout.

## Decisions

- Keep code and Docker build inputs in `svu-ai`. Use a private organization repo, suggested name `svu-ai-deploy`, for the deployment workflow, manifests, and GitHub Release assets. Restrict the VM-connected runner group to the private deployment repo and trusted contributors. Public source releases can describe source versions. Publishing a stable **private deployment release** is the only automatic production trigger.
- Check out the private release tag and read a manifest containing the public source commit SHA, model version, model asset release tag, exact asset name, and SHA-256 of the archive. A new model asset may be attached to the same draft release. An API-only release references the earlier asset. The same-repository workflow token uses `contents: read` for private assets.
- The training operator exports a bundle with the fine-tuned weights, model configuration, tokenizer, exact training label mapping, and model release ID. The runner downloads a pinned private asset into a temporary path, validates its digest and contents, then stages it atomically under a versioned directory on the VM, such as `/srv/svu-ai/models/<model-version>/`. Check cached bundle identity against the manifest before reuse. Never overwrite the active bundle in place.
- Build the CPU inference image locally on the VM from the pinned source commit. Use a read-only bind mount and `SVU_MODEL_DIR`. Keep runtime dependencies pinned and exclude the corpus, checkpoints, notebooks, and training tools from the build inputs. The production image must load the bundle with networking disabled. Preserve the request and response shape of both prediction endpoints. Check readiness and send a synthetic prediction that validates the reported model version.
- For v1 use a runner on the VM if available. If the existing runner is elsewhere, first confirm it reaches the VM over SSH, then transfer the staged bundle and invoke the same deploy script there. Serialize deploy jobs for the VM. Download, validate and build before replacing the running container. Retain the previous known-good image and bundle. If a first deploy fails, report it and clean up the failed candidate. If a later deploy fails after replacement, the runbook restores the previous pair manually.

## Risks / Trade-offs

- A single container replacement can cause brief downtime. The initial run has no previous pair.
- Docker availability is confirmed. Runner location, its access to the Docker daemon, VM architecture and memory, service exposure, and org authorization for a private artifact repository still need verification.
- Publishing a release is an operator action. Copying the model to the VM and deploying after publication are automatic. A first live release requires the VM administrator's setup and an authorized release operator.
