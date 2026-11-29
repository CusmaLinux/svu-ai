# SVU AI deployment

This directory is the template for the private `CusmaLinux/svu-ai-deploy` repository. Copy its contents, including the hidden `.github` directory, to the private repository. Keep training checkpoints and release archives out of Git. Attach the archive to a private release. Each release pins a public API commit and the model archive's private release tag, name, and SHA-256.

## Runner and VM

In **CusmaLinux → Settings → Actions → Runners**, identify where the shared runner service runs. On that host, use `hostname -f` and `systemctl list-units 'actions.runner.*'` to identify the host and service. For a selected service, run `systemctl show SERVICE -p User` to identify its account. Compare the hostname with the Docker VM. If they differ, test the dedicated SSH deployment account from the runner host over the VPN:

```bash
ssh -o BatchMode=yes -o StrictHostKeyChecking=yes DEPLOY_USER@VM_VPN_DNS \
  'hostname -f && docker info --format "{{.ServerVersion}}" && test -w /srv/svu-ai/models'
```

In **CusmaLinux → Settings → Actions → Runner groups**, create `svu-api-deploy` with **Selected repositories** and grant access to `svu-ai-deploy`. Register a separate runner service for the deployment group with the label `svu-api-prod`. Use **CusmaLinux → Settings → Actions → Runners → New runner** for the registration commands and add `--runnergroup svu-api-deploy --labels svu-api-prod --name svu-api-prod` to the Linux runner's `config.sh` command. Install the separate service with its deployment account. Keep the existing runner and its repository access in place. Limit private repo write access, especially workflow edits and release publication, to trusted maintainers.

On the Docker VM, substitute the account name and use a path on the dedicated persistent disk. Check the mount with `findmnt -T /srv/svu-ai/models` after creating the directory.

```bash
deploy_user=DEPLOY_USER
sudo install -d -o "$deploy_user" -g "$(id -gn "$deploy_user")" -m 0755 /srv/svu-ai/models
sudo -u "$deploy_user" docker info --format '{{.ServerVersion}}'
sudo -u "$deploy_user" sh -c 'probe=$(mktemp /srv/svu-ai/models/.write-test.XXXXXX) && rm -- "$probe"'
findmnt -T /srv/svu-ai/models
df -h /srv/svu-ai/models
free -h
```

If using system Docker on the dedicated VM and `docker info` fails for the deployment user, the VM administrator can grant Docker access with `sudo usermod -aG docker "$deploy_user"`. Docker socket access grants host-level privileges. Reconnect the SSH session or restart only the **new** runner service before retesting. Install Git, Docker, Python 3.11+, and `flock` on the VM. Install GitHub CLI, Python 3.11+, and `sha256sum` on the runner. SSH mode also needs OpenSSH client and SCP on the runner, plus inbound SSH access from the runner over the VPN. The VM needs network access during builds to fetch public API source, the base image and Python packages.

Under **svu-ai-deploy → Settings → Secrets and variables → Actions → Variables**, set `SVU_DEPLOY_MODE` to `local` if the runner is on the VM or `ssh` otherwise. `SVU_MODEL_ROOT` defaults to `/srv/svu-ai/models`. `SVU_BIND_IP` defaults to loopback. Set it to the VM's IPv4 VPN address for direct VPN clients. `SVU_PORT` defaults to `8000`, and `SVU_CONTAINER_NAME` defaults to `svu-ai`. For SSH also add variable `SVU_SSH_TARGET` (`DEPLOY_USER@VM_VPN_DNS`) and secrets `SVU_SSH_PRIVATE_KEY` and `SVU_SSH_KNOWN_HOSTS` under **Secrets → New repository secret**. Verify the VM host key against the key obtained directly from the VM before adding the known-hosts entry.

## Build and verify on a disposable target

From the API checkout after exporting the bundle:

```bash
version=v6-distilbeto-seed42-v1
bundle="$PWD/dist/model-bundles/$version"
docker build -t svu-ai:offline-test .
docker run --rm --network none svu-ai:offline-test python -c '
import pathlib, torch
root = pathlib.Path("/app")
assert torch.version.cuda is None and torch.version.hip is None
assert not any(root.rglob("*.csv"))
assert not any(root.rglob("*.pt"))
assert not any(root.rglob("*.safetensors"))
'
docker run -d --name svu-ai-offline-test --network none \
  --mount "type=bind,src=$bundle,dst=/model,readonly" svu-ai:offline-test
docker inspect --format '{{range .Mounts}}{{println .Destination .RW}}{{end}}' svu-ai-offline-test
docker exec svu-ai-offline-test python -m api.smoke "$version" --batch
docker rm -f svu-ai-offline-test
```

On a disposable Docker target exercise the same VM deployment script before publishing. Copy `deploy.sh`, `model_bundle.py`, the real manifest and its archive to one workspace. In that workspace run:

```bash
test_models=$(mktemp -d)
bash deploy.sh "$PWD" v1.0.0 "$test_models" 127.0.0.1 18000 svu-ai-staging
docker exec svu-ai-staging python -m api.smoke v6-distilbeto-seed42-v1 --batch
```

Move the disposable workspace copy of the archive aside and run again with tag `v1.0.1`. The log should show reuse. Test a manifest with a wrong digest and confirm the staging service's container ID remains the same. Remove both disposable containers after testing. Keep production's last good container and model directory.

## First release

From the API checkout with its dependencies installed, export once. The selected trained checkpoint is `modelos_v6/distilbeto/seed_42/modelo.pt`. If the archive already exists, use that exact file.

```bash
python scripts/export_distilbeto.py v6-distilbeto-seed42-v1
sha256sum dist/model-bundles/v6-distilbeto-seed42-v1.tar.gz
```

Push the tested API changes, then use the full resulting API SHA for `api_commit`. From the private repo clone, copy the template if needed, create `release-manifest.json` from `release-manifest.example.json`, and fill `api_commit` and `sha256`. Commit and push the manifest and workflow. For initial release `v1.0.0`, use that tag for `asset_tag`.

```bash
asset=/absolute/path/to/svu-ai/dist/model-bundles/v6-distilbeto-seed42-v1.tar.gz
ops_commit=$(git rev-parse HEAD)
gh release create v1.0.0 "$asset" --repo CusmaLinux/svu-ai-deploy \
  --draft --target "$ops_commit" --title "SVU AI v1.0.0" \
  --notes "Deploy the pinned FastAPI commit and DistilBETO seed-42 bundle."
gh release view v1.0.0 --repo CusmaLinux/svu-ai-deploy --json isDraft,assets
```

Once VM permissions, runner access, and the disposable test pass, publish the draft as stable. Under **svu-ai-deploy → Actions → Deploy stable SVU AI release**, confirm the deployment log reports the tag and model version. From the VPN or VM, use the published bind address with `python -m api.smoke VERSION --url http://BIND_IP:PORT` in the API checkout to verify the published port.

```bash
gh release edit v1.0.0 --repo CusmaLinux/svu-ai-deploy --draft=false --prerelease=false
gh run list --repo CusmaLinux/svu-ai-deploy --workflow deploy.yml --event release
```

## API and model updates

For an API-only update, update only `api_commit`, commit the manifest, and publish a new stable release. Keep all four model fields identical. The deployment verifies and uses the on-disk bundle and skips download. For a model update, export under a new model version, attach the exact archive to a new draft and pin its version, tag, filename and checksum. Publish after validating the draft.

Before publishing a retrained model, evaluate the candidate and deployed bundle on the same held-out, anonymized real PQRS set. Record both bundle versions and the dataset revision, then compare macro F1, per-office precision and recall, confusion matrix, top-three accuracy, and confidence and review rates using the deployed review threshold. Review high-confidence errors and regressions for offices affected by misrouting with the PQRS owner. Record the accepted trade-offs and approval privately before publishing the model update.

## Restore the previous pair

On the VM as the deployment account, wait for any deployment to finish. Take the same lock and restore the retained container, which has its original image ID and read-only model mount. The commands below assume the default container and model paths.

```bash
(
  set -e
  exec 9>/srv/svu-ai/models/.deploy.lock
  flock -x 9
  old_version=$(docker inspect --format '{{index .Config.Labels "org.cusmalinux.svu.model"}}' svu-ai-previous)
  if docker container inspect svu-ai >/dev/null 2>&1; then
    docker stop svu-ai
    docker rename svu-ai "svu-ai-replaced-$(date +%s)"
  fi
  docker rename svu-ai-previous svu-ai
  docker start svu-ai
  docker exec svu-ai python -m api.smoke "$old_version"
)
```

For a later audited rollback, copy the known-good release manifest into a fresh stable release. Keep the original model asset tag and checksum. Retain the stopped previous container and its bundle during normal Docker and disk maintenance.
