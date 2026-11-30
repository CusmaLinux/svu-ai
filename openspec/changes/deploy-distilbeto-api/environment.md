# Prepare the deployment environment

## Developer workstation

1. Use the existing `svu-ai` checkout and verify the initial checkpoint is present with `ls -lh modelos_v6/distilbeto/seed_42/modelo.pt`.
2. The implementation session runs OpenSpec validation from the repo root. If the CLI is available, run `openspec validate deploy-distilbeto-api --strict`. Otherwise, try `npx --yes --package @fission-ai/openspec -- openspec validate deploy-distilbeto-api --strict` with access to the npm registry. A global install and any OpenSpec setup on the VM or runner are unnecessary.

## GitHub organization

1. Use the private `CusmaLinux/svu-ai-deploy` repository for the workflow, manifest, and model assets.
2. Verify the VM runner is available to `svu-ai-deploy` and to any existing repository that uses it. The workflow selects it using `runs-on: self-hosted`.
3. Plan to attach the initial bundle to a draft private release. Commit the manifest before tagging the release. API-only updates can point to the same asset tag and checksum.

## VM and runner

1. Check `docker info` as the runner service account on the VM.
2. Verify the runner can write to the persistent model directory, `/srv/svu-ai/models` by default. The API binds to `127.0.0.1:8000` for callers on the VM.
3. Check the runner has `git`, `gh`, Python 3.11 or newer, `flock`, and `sha256sum`. Verify it can reach GitHub and the registries required to build the image.
4. After implementation is tested, attach the model bundle, publish the first private deployment release, and verify the workflow log and prediction version. The runner copies the bundle automatically.
