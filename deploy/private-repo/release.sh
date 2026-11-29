#!/usr/bin/env bash
# Run on the GitHub Actions runner. GH_TOKEN stays on the runner.
set -Eeuo pipefail
cd -- "$(dirname -- "$0")"

tag=${1:?release tag required}
[[ $tag =~ ^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$ ]]
[[ ${GITHUB_REPOSITORY:?} = CusmaLinux/svu-ai-deploy ]]
model_root=${SVU_MODEL_ROOT:-/srv/svu-ai/models}

work=$(mktemp -d)
target=
remote_work=
cleanup() {
    if [[ -n $remote_work ]]; then
        ssh "${ssh_opts[@]}" "$target" "rm -rf -- '$remote_work'" || true
    fi
    rm -rf -- "$work"
}
trap cleanup EXIT

cp deploy.sh model_bundle.py release-manifest.json "$work"
fields=$(python3 "$work/model_bundle.py" "$work/release-manifest.json" fields)
mapfile -t fields <<< "$fields"
asset_tag=${fields[2]}
asset_name=${fields[3]}
digest=${fields[4]}

remote() {
    local command
    printf -v command '%q ' "$@"
    ssh "${ssh_opts[@]}" "$target" "$command"
}

case ${SVU_DEPLOY_MODE:-local} in
    local)
        check=(python3 "$work/model_bundle.py" "$work/release-manifest.json" check "$model_root")
        deploy=(bash "$work/deploy.sh" "$work")
        ;;
    ssh)
        [[ ${SVU_SSH_TARGET:?} =~ ^[a-zA-Z0-9_-]+@[a-zA-Z0-9.-]+$ ]]
        [[ -n ${SVU_SSH_PRIVATE_KEY:?} && -n ${SVU_SSH_KNOWN_HOSTS:?} ]]
        target=$SVU_SSH_TARGET
        (umask 077; printf '%s\n' "$SVU_SSH_PRIVATE_KEY" > "$work/key";
                    printf '%s\n' "$SVU_SSH_KNOWN_HOSTS" > "$work/known_hosts")
        ssh_opts=(-i "$work/key" -o IdentitiesOnly=yes -o BatchMode=yes
                  -o StrictHostKeyChecking=yes -o "UserKnownHostsFile=$work/known_hosts")
        remote_tmp=$(remote mktemp -d /tmp/svu-release.XXXXXXXX)
        [[ $remote_tmp =~ ^/tmp/svu-release\.[a-zA-Z0-9]+$ ]]
        remote_work=$remote_tmp
        scp "${ssh_opts[@]}" "$work"/{deploy.sh,model_bundle.py,release-manifest.json} "$target:$remote_work/"
        check=(remote python3 "$remote_work/model_bundle.py" "$remote_work/release-manifest.json" check "$model_root")
        deploy=(remote bash "$remote_work/deploy.sh" "$remote_work")
        ;;
    *) printf 'SVU_DEPLOY_MODE must be local or ssh\n' >&2; exit 1 ;;
esac

if "${check[@]}"; then
    printf 'Reusing model files on the deployment VM\n'
else
    status=$?
    [[ $status = 3 ]] || exit "$status"
    gh release download "$asset_tag" --repo "$GITHUB_REPOSITORY" --pattern "$asset_name" --dir "$work"
    printf '%s  %s\n' "$digest" "$work/$asset_name" | sha256sum --check --status
    if [[ -n $remote_work ]]; then
        scp "${ssh_opts[@]}" "$work/$asset_name" "$target:$remote_work/"
    fi
fi

"${deploy[@]}" "$tag" "$model_root" "${SVU_BIND_IP:-127.0.0.1}" "${SVU_PORT:-8000}" "${SVU_CONTAINER_NAME:-svu-ai}"
