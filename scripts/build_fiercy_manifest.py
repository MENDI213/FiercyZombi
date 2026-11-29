#!/usr/bin/env python3
"""Build the SHA-256 manifest consumed by FiercyLauncher.

Only game content directories are scanned. Minecraft runtime folders, Java,
assets, libraries, saves and local logs are deliberately never included.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOTS = (
    "mods", "config", "defaultconfigs", "kubejs", "tacz",
    "resourcepacks", "shaderpacks", "datapacks",
)
ROOT_SETTINGS_FILES = frozenset({
    "options.txt", "optionsshaders.txt", "optionsof.txt", "optionsprofiles.txt",
})
MAX_RAW_FILE_SIZE = 90 * 1024 * 1024
MAX_RELEASE_ASSET_SIZE = 2_000_000_000 - 1
IGNORE_NAMES = {".gitkeep", ".ds_store", "thumbs.db"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_pack_config(path: Path) -> dict:
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Не удалось прочитать {path.name}: {exc}") from exc
    required = ("id", "name", "version", "minecraft_version", "loader", "loader_version")
    missing = [key for key in required if not str(payload.get(key, "")).strip()]
    if missing:
        raise SystemExit("В fiercy-pack.json не заполнены поля: " + ", ".join(missing))
    if payload["id"] != "fiercyzombi":
        raise SystemExit("id в fiercy-pack.json должен быть fiercyzombi")
    if payload["minecraft_version"] != "1.21.1" or payload["loader"] != "neoforge":
        raise SystemExit("Текущая версия FiercyLauncher ожидает Minecraft 1.21.1 + NeoForge")
    if not str(payload["loader_version"]).startswith("21.1."):
        raise SystemExit("Для Minecraft 1.21.1 укажи NeoForge версии 21.1.x")
    return payload


def is_git_lfs_tracked(root: Path, relative_path: str) -> bool:
    """Return True when Git attributes mark this path as an LFS object."""
    try:
        result = subprocess.run(
            ["git", "check-attr", "filter", "--", relative_path],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    if result.returncode != 0:
        return False
    return result.stdout.strip().endswith(": filter: lfs")


def is_lfs_pointer(path: Path) -> bool:
    """Detect an unmaterialized Git LFS pointer before hashing it as content."""
    try:
        with path.open("rb") as handle:
            header = handle.read(128)
        return header.startswith(b"version https://git-lfs.github.com/spec/v1\n")
    except OSError:
        return False


def collect_files(root: Path) -> tuple[list[dict], list[Path]]:
    entries: list[dict] = []
    release_assets_dir = root / "dist" / "fiercy-release-assets"
    if release_assets_dir.exists():
        shutil.rmtree(release_assets_dir)
    release_assets_dir.mkdir(parents=True, exist_ok=True)
    too_large: list[str] = []
    skipped_packwiz: list[str] = []
    release_assets: dict[str, Path] = {}
    for folder in ROOTS:
        directory = root / folder
        if not directory.is_dir():
            continue
        for path in sorted(directory.rglob("*")):
            if path.is_symlink() or not path.is_file():
                continue
            name = path.name.casefold()
            if name in IGNORE_NAMES or name.endswith((".part", ".tmp", ".disabled")):
                continue
            rel = path.relative_to(root).as_posix()
            if name.endswith(".pw.toml"):
                skipped_packwiz.append(rel)
                continue
            # mods/ contains installed JARs; sidecar metadata is not copied.
            if folder == "mods" and path.suffix.casefold() != ".jar":
                continue
            size = path.stat().st_size
            if is_lfs_pointer(path):
                raise SystemExit(
                    f"{rel} выглядит как Git LFS pointer, а не как реальный файл. "
                    "В GitHub Actions включи checkout lfs: true и проверь, что LFS-объект успешно загружен."
                )
            lfs_tracked = is_git_lfs_tracked(root, rel)
            if size > 100 * 1024 * 1024 and not lfs_tracked:
                raise SystemExit(
                    f"{rel} имеет размер {size / 1024 / 1024:.1f} MiB и не отслеживается Git LFS. "
                    "GitHub блокирует обычные Git-файлы больше 100 MiB. "
                    "Выполни git lfs track для этого файла, закоммить .gitattributes и включи checkout lfs: true."
                )
            if size > MAX_RELEASE_ASSET_SIZE:
                too_large.append(f"{rel} ({size / 1024 / 1024:.1f} MiB)")
                continue
            digest = sha256(path)
            entry = {"path": rel, "size": size, "sha256": digest}
            if lfs_tracked or size > MAX_RAW_FILE_SIZE:
                # Raw GitHub serves the small LFS pointer, not the binary. Always
                # publish LFS-tracked content as a Release asset, even below 90 MiB.
                # Large non-LFS files (>90 MiB) are also moved to content-addressed assets.
                asset_name = f"{digest}.bin"
                asset_path = release_assets_dir / asset_name
                if asset_name not in release_assets:
                    shutil.copy2(path, asset_path)
                    release_assets[asset_name] = asset_path
                entry.update({"delivery": "release_asset", "asset_name": asset_name})
            else:
                entry["delivery"] = "raw"
            entries.append(entry)
    # Minecraft client options live at the root of the instance, not in config/.
    # Include only explicitly allow-listed files; never scan arbitrary repository-root files.
    for filename in sorted(ROOT_SETTINGS_FILES):
        path = root / filename
        if path.is_symlink() or not path.is_file():
            continue
        rel = filename
        size = path.stat().st_size
        if is_lfs_pointer(path):
            raise SystemExit(
                f"{rel} выглядит как Git LFS pointer. В Actions должен быть включён checkout lfs: true."
            )
        lfs_tracked = is_git_lfs_tracked(root, rel)
        if size > 100 * 1024 * 1024 and not lfs_tracked:
            raise SystemExit(
                f"{rel} больше 100 MiB, но не отслеживается Git LFS. Выполни git lfs track."
            )
        if size > MAX_RELEASE_ASSET_SIZE:
            too_large.append(f"{rel} ({size / 1024 / 1024:.1f} MiB)")
            continue
        digest = sha256(path)
        entry = {"path": rel, "size": size, "sha256": digest}
        if lfs_tracked or size > MAX_RAW_FILE_SIZE:
            asset_name = f"{digest}.bin"
            asset_path = release_assets_dir / asset_name
            if asset_name not in release_assets:
                shutil.copy2(path, asset_path)
                release_assets[asset_name] = asset_path
            entry.update({"delivery": "release_asset", "asset_name": asset_name})
        else:
            entry["delivery"] = "raw"
        entries.append(entry)

    if too_large:
        raise SystemExit(
            "Эти файлы превышают лимит 2 GiB одного GitHub Release asset:\n  "
            + "\n  ".join(too_large)
        )
    if skipped_packwiz:
        print("Пропущены метаданные Packwiz (не являются игровыми файлами):", file=sys.stderr)
        for item in skipped_packwiz:
            print("  " + item, file=sys.stderr)
        if not any(item["path"].startswith("mods/") for item in entries):
            raise SystemExit(
                "В mods/ найдены только *.pw.toml, но не сами JAR-файлы. "
                "Текущий FiercyLauncher ожидает готовые .jar в mods/. "
                "Сначала экспортируй Packwiz-пакет в готовые файлы или используй отдельный Packwiz importer."
            )
    if not entries:
        raise SystemExit(
            "В управляемых папках не найдено ни одного игрового файла. "
            "Пустой манифест не будет опубликован, чтобы лаунчер не удалил установленную сборку."
        )
    entries.sort(key=lambda item: item["path"].casefold())
    assets = sorted(release_assets.values())
    if len(assets) > 1000:
        raise SystemExit(
            f"В этой версии GitHub Release может содержать не более 1000 крупных файлов; найдено {len(assets)}. "
            "Объедини большие файлы в несколько разумных архивов."
        )
    if not assets:
        try:
            release_assets_dir.rmdir()
            release_assets_dir.parent.rmdir()
        except OSError:
            pass
    return entries, assets


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--revision", default=os.environ.get("GITHUB_SHA", ""))
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    revision = str(args.revision).strip().lower()
    if len(revision) != 40 or any(char not in "0123456789abcdef" for char in revision):
        raise SystemExit("Не удалось определить полный GITHUB_SHA текущего commit")

    pack = load_pack_config(root / "fiercy-pack.json")
    files, release_assets = collect_files(root)
    release_tag = "fiercyzombi-assets"
    manifest = {
        "schema_version": 1,
        "pack": pack,
        "source": {
            "owner": "MENDI213",
            "repo": "FiercyZombi",
            "branch": "main",
            "revision": revision,
            "release_tag": release_tag
        },
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "files": files
    }
    target = root / "fiercy-manifest.json"
    temporary = target.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(target)
    print(f"Manifest generated: {len(files)} files, {sum(x['size'] for x in files) / 1024 / 1024:.1f} MiB")
    print(f"Release assets: {len(release_assets)}")
    print(f"Version: {pack['version']} · Minecraft {pack['minecraft_version']} · {pack['loader']} {pack['loader_version']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
