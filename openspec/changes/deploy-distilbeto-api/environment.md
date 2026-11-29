# Prepare the deployment environment

## Developer workstation

1. Use the existing `svu-ai` checkout and verify the initial checkpoint is present with `ls -lh modelos_v6/distilbeto/seed_42/modelo.pt`.
2. The implementation session runs OpenSpec validation from the repo root. If the CLI is available, run `openspec validate deploy-distilbeto-api --strict`. Otherwise, try `npx --yes --package @fission-ai/openspec -- openspec validate deploy-distilbeto-api --strict` with access to the npm registry. A global install and any OpenSpec setup on the VM or runner are unnecessary.

## GitHub organization

1. Provision a private deployment repository, for example `CusmaLinux/svu-ai-deploy`. Confirm approval to store the trained weights in its GitHub Releases. Add the implementation workflow and manifest once ready.
2. Restrict the deployment runner group to the private repo. Use a dedicated runner label, for example `svu-api-prod`. Limit release publication and workflow edits to trusted maintainers.
3. Plan to attach the initial bundle to a draft private release. Commit the manifest before tagging the release. API-only updates can point to the same asset tag and checksum.

## VM and runner

1. Confirm whether the runner runs on the VM. If it does, check `docker info` as the runner service account. Otherwise, confirm the runner can connect to the VM using the deployment account over the VPN, and that the account can run `docker info` on the VM. Configure SSH credentials and verified host keys through the private repo if SSH is needed.
2. Give the deployment account write access to a persistent model directory, for example `/srv/svu-ai/models`. Confirm the image can read the deployed files, the Docker host has build storage, and the VM has enough available RAM to serve the model. Confirm the internal API port and bind address before rollout.
3. Check the runner has `git`, `gh`, `curl`, `tar`, and `sha256sum`. Confirm access to GitHub and required base images and package indexes during build. The deployed API loads from disk.
4. After implementation is tested, attach the model bundle, publish the first private deployment release, and verify the workflow log and prediction version. The runner copies the bundle automatically.
