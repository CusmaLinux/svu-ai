#!/usr/bin/env bash
# Run on the Docker VM, with the manifest and optional archive in the workspace.
set -Eeuo pipefail

workspace=$1
release=$2
model_root=${3:-/srv/svu-ai/models}
bind_ip=${4:-127.0.0.1}
port=${5:-8000}
name=${6:-svu-ai}
previous=$name-previous
trial=$name-offline-$$

[[ $model_root = /* && $model_root != *,* && -w $model_root && -x $model_root ]]
[[ $bind_ip =~ ^[0-9.]+$ && $port =~ ^[0-9]{1,5}$ && $name =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]]
docker info --format '{{.ServerVersion}}'
exec 9>"$model_root/.deploy.lock"
flock --exclusive 9

manifest=$workspace/release-manifest.json
fields=$(python3 "$workspace/model_bundle.py" "$manifest" fields)
mapfile -t fields <<< "$fields"
api_commit=${fields[0]}
version=${fields[1]}
asset=${fields[3]}
model_dir=$model_root/$version
mount=type=bind,source=$model_dir,target=/model,readonly
image=svu-ai-api:$api_commit

python3 "$workspace/model_bundle.py" "$manifest" stage "$model_root" "$workspace/$asset"

# Managed containers have a release label. A similarly named external service is an error.
for container in "$name" "$previous"; do
    if docker container inspect "$container" >/dev/null 2>&1; then
        [[ -n $(docker inspect --format '{{index .Config.Labels "org.cusmalinux.svu.release"}}' "$container") ]]
    fi
done

source_dir=$(mktemp -d "$workspace/source.XXXXXXXX")
git -C "$source_dir" init -q
git -C "$source_dir" fetch --quiet --depth=1 https://github.com/CusmaLinux/svu-ai.git "$api_commit"
git -C "$source_dir" checkout --quiet --detach FETCH_HEAD
[[ $(git -C "$source_dir" rev-parse HEAD) = "$api_commit" ]]
docker build --tag "$image" "$source_dir"

cleanup_trial() {
    docker rm -f "$trial" >/dev/null 2>&1 || true
}
trap cleanup_trial EXIT
docker run --detach --name "$trial" --network none --mount "$mount" "$image"
docker exec "$trial" python -m api.smoke "$version" --batch
cleanup_trial
trap - EXIT

if docker container inspect "$name" >/dev/null 2>&1; then
    if docker container inspect "$previous" >/dev/null 2>&1; then
        docker rm "$previous"
    fi
    docker rename "$name" "$previous"
    docker stop "$previous"
fi

if docker run --detach --name "$name" --restart unless-stopped --mount "$mount" \
    --publish "$bind_ip:$port:8000" \
    --label "org.cusmalinux.svu.release=$release" \
    --label "org.cusmalinux.svu.model=$version" \
    --label "org.cusmalinux.svu.api-commit=$api_commit" "$image" &&
    docker exec "$name" python -m api.smoke "$version"; then
    printf 'Release %s served model %s on %s:%s\n' "$release" "$version" "$bind_ip" "$port"
else
    docker logs --tail 50 "$name" >&2 || true
    docker rm -f "$name" >/dev/null 2>&1 || true
    printf 'Release %s failed. See the rollback section of the runbook.\n' "$release" >&2
    exit 1
fi
