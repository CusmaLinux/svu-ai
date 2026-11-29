"""Validate a release manifest and stage a verified model on persistent disk."""
import argparse
import hashlib
import json
import re
import shutil
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory

STABLE_TAG = r"v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)"
FILE_NAME = r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}"
REQUIRED = {"bundle.json", "config.json", "label_map.json", "model.safetensors",
            "tokenizer.json", "tokenizer_config.json"}
OPTIONAL = {"special_tokens_map.json", "vocab.txt", "added_tokens.json", "README.md"}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_manifest(path):
    manifest = read_json(path)
    for key, pattern in {
        "api_commit": r"[0-9a-f]{40}", "model_version": FILE_NAME,
        "asset_tag": STABLE_TAG, "asset_name": FILE_NAME + r"\.tar\.gz",
        "sha256": r"[0-9a-f]{64}",
    }.items():
        if not re.fullmatch(pattern, manifest[key]):
            raise ValueError(f"Invalid manifest field: {key}")
    return manifest


def file_hash(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def model_identity(manifest):
    return {key: manifest[key] for key in ("model_version", "asset_tag", "asset_name", "sha256")}


def verify_files(directory, version):
    paths = {path.name: path for path in directory.iterdir() if path.name != ".verified.json"}
    if (not REQUIRED <= paths.keys() or not paths.keys() <= REQUIRED | OPTIONAL
            or any(path.is_symlink() or not path.is_file() for path in paths.values())):
        raise ValueError("Invalid model bundle file set")
    metadata = read_json(directory / "bundle.json")
    if metadata["format"] != 1 or metadata["model"] != "distilbeto" or metadata["version"] != version:
        raise ValueError("Bundle metadata does not match the manifest")
    return {name: file_hash(path) for name, path in paths.items()}


def check_cache(directory, manifest):
    if directory.is_symlink():
        raise ValueError("Model directory cannot be a symlink")
    if not directory.exists():
        return False
    receipt = read_json(directory / ".verified.json")
    if receipt["identity"] != model_identity(manifest):
        raise ValueError("Cached version has a different asset identity. Use a new model version.")
    if receipt["files"] != verify_files(directory, manifest["model_version"]):
        raise ValueError("Cached bundle file digest mismatch")
    return True


def stage(directory, manifest, archive):
    if check_cache(directory, manifest):
        print(f"Reusing {directory}")
        return
    if file_hash(archive) != manifest["sha256"]:
        raise ValueError("Model archive SHA-256 mismatch")

    directory.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".stage-", dir=directory.parent) as staging:
        bundle = Path(staging) / "bundle"
        bundle.mkdir(mode=0o755)
        with tarfile.open(archive, "r:gz") as tar:
            for member in tar:
                if not member.isfile() or member.name not in REQUIRED | OPTIONAL:
                    raise ValueError(f"Unexpected archive entry: {member.name}")
                path = bundle / member.name
                with tar.extractfile(member) as source, path.open("xb") as output:
                    shutil.copyfileobj(source, output)
                path.chmod(0o644)
        files = verify_files(bundle, manifest["model_version"])
        (bundle / ".verified.json").write_text(json.dumps({
            "identity": model_identity(manifest), "files": files,
        }), encoding="utf-8")
        bundle.chmod(0o755)
        bundle.rename(directory)
    print(f"Staged {directory}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("fields")
    check = commands.add_parser("check")
    check.add_argument("root", type=Path)
    install = commands.add_parser("stage")
    install.add_argument("root", type=Path)
    install.add_argument("archive", type=Path)
    args = parser.parse_args()
    try:
        manifest = read_manifest(args.manifest)
        if args.command == "fields":
            for key in ("api_commit", "model_version", "asset_tag", "asset_name", "sha256"):
                print(manifest[key])
            return
        destination = args.root / manifest["model_version"]
        if args.command == "check":
            raise SystemExit(0 if check_cache(destination, manifest) else 3)
        stage(destination, manifest, args.archive)
    except (OSError, ValueError, TypeError, KeyError, tarfile.TarError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
