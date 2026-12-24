#!/usr/bin/env python3
"""Validate the public stable manifest and bootstrap this repository ships.

Clients read installer/update-stable.json and scripts/bootstrap.ps1 from main.
This check fails closed when those files are missing, inconsistent, or when the
advertised installer hash does not match the published GitHub release.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

REPO = "RandomDevelopment/gpu-tester-releases"
MANIFEST_REL = Path("installer/update-stable.json")
BOOTSTRAP_REL = Path("scripts/bootstrap.ps1")
MANIFEST_URL = f"https://raw.githubusercontent.com/{REPO}/main/installer/update-stable.json"
BOOTSTRAP_URL = f"https://raw.githubusercontent.com/{REPO}/main/scripts/bootstrap.ps1"
VERSION_RE = re.compile(r"\A(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\Z")
SHA256_RE = re.compile(r"\A[0-9a-fA-F]{64}\Z")
PUBLISHED_AT_RE = re.compile(
    r"\A\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})\Z"
)
REQUIRED_FIELDS = (
    "channel",
    "version",
    "releaseRef",
    "payloadType",
    "installerUrl",
    "installerSha256",
    "bootstrapUrl",
    "releaseNotesUrl",
    "publishedAt",
)


class CheckError(Exception):
    pass


def fail(message: str) -> None:
    raise CheckError(message)


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "gpu-tester-releases-ci"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            if response.status != 200:
                fail(f"Download failed for {url}: HTTP {response.status}")
            return response.read()
    except urllib.error.HTTPError as exc:
        fail(f"Download failed for {url}: HTTP {exc.code}")
    except urllib.error.URLError as exc:
        fail(f"Download failed for {url}: {exc.reason}")
    raise CheckError(f"Download failed for {url}")


def load_manifest(root: Path) -> dict:
    path = root / MANIFEST_REL
    if not path.is_file():
        fail(f"Missing {MANIFEST_REL.as_posix()}. Bootstrap and the updater read this file from main.")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        fail(f"{MANIFEST_REL.as_posix()} is not valid JSON: {exc}")
    if not isinstance(payload, dict):
        fail(f"{MANIFEST_REL.as_posix()} must be a JSON object.")
    missing = [field for field in REQUIRED_FIELDS if field not in payload]
    if missing:
        fail(f"{MANIFEST_REL.as_posix()} is missing fields: {', '.join(missing)}")
    return payload


def expect_string(manifest: dict, field: str) -> str:
    value = manifest[field]
    if not isinstance(value, str) or not value:
        fail(f"Manifest field {field} must be a non-empty string.")
    return value


def validate_manifest_fields(manifest: dict) -> dict[str, str]:
    channel = expect_string(manifest, "channel")
    version = expect_string(manifest, "version")
    release_ref = expect_string(manifest, "releaseRef")
    payload_type = expect_string(manifest, "payloadType")
    installer_url = expect_string(manifest, "installerUrl")
    installer_sha256 = expect_string(manifest, "installerSha256")
    bootstrap_url = expect_string(manifest, "bootstrapUrl")
    release_notes_url = expect_string(manifest, "releaseNotesUrl")
    published_at = expect_string(manifest, "publishedAt")

    if channel != "stable":
        fail(f"Manifest channel must be stable, not {channel!r}.")
    if payload_type != "installer-exe":
        fail(f"Manifest payloadType must be installer-exe, not {payload_type!r}.")
    if not VERSION_RE.fullmatch(version):
        fail(f"Manifest version must be X.Y.Z, not {version!r}.")
    if release_ref != f"v{version}":
        fail(f"Manifest releaseRef must be v{version}, not {release_ref!r}.")

    expected_installer = (
        f"https://github.com/{REPO}/releases/download/v{version}/"
        f"RDGpuTester-{version}-stable-Setup.exe"
    )
    if installer_url != expected_installer:
        fail(
            "Manifest installerUrl must be the versioned GitHub Setup download "
            f"{expected_installer}, not {installer_url!r}."
        )
    if not SHA256_RE.fullmatch(installer_sha256):
        fail("Manifest installerSha256 must be a 64-character SHA-256 hex digest.")
    if bootstrap_url != BOOTSTRAP_URL:
        fail(f"Manifest bootstrapUrl must be {BOOTSTRAP_URL}, not {bootstrap_url!r}.")
    expected_notes = f"https://github.com/{REPO}/releases/tag/v{version}"
    if release_notes_url != expected_notes:
        fail(f"Manifest releaseNotesUrl must be {expected_notes}, not {release_notes_url!r}.")
    if not PUBLISHED_AT_RE.fullmatch(published_at):
        fail("Manifest publishedAt must be an ISO-8601 timestamp with an offset.")

    return {
        "version": version,
        "installerUrl": installer_url,
        "installerSha256": installer_sha256.upper(),
    }


def validate_bootstrap(root: Path) -> None:
    path = root / BOOTSTRAP_REL
    if not path.is_file():
        fail(f"Missing {BOOTSTRAP_REL.as_posix()}.")
    source = path.read_text(encoding="utf-8")
    required = (
        (MANIFEST_URL, "fetch the public stable manifest"),
        ("installerSha256", "read the manifest SHA-256"),
        ("Get-FileHash", "hash the downloaded Setup"),
        ("RDGpuTester-$version-stable-Setup.exe", "build the versioned GitHub Setup URL"),
        ("Setup hash mismatch", "stop when the Setup hash does not match"),
    )
    for needle, purpose in required:
        if needle not in source:
            fail(f"{BOOTSTRAP_REL.as_posix()} must {purpose}.")
    if "gitlab." in source.lower():
        fail(f"{BOOTSTRAP_REL.as_posix()} still points at a GitLab download address.")


def validate_published_installer(fields: dict[str, str]) -> None:
    installer = fetch(fields["installerUrl"])
    digest = hashlib.sha256(installer).hexdigest().upper()
    if digest != fields["installerSha256"]:
        fail(
            "Manifest installerSha256 does not match the published Setup. "
            f"manifest={fields['installerSha256']} published={digest}"
        )

    sidecar_url = fields["installerUrl"] + ".sha256"
    sidecar = fetch(sidecar_url).decode("utf-8", errors="replace").strip()
    sidecar_hash = sidecar.split()[0].upper() if sidecar else ""
    if sidecar_hash != fields["installerSha256"]:
        fail(
            "Published SHA-256 sidecar does not match the manifest. "
            f"sidecar={sidecar_hash or '<empty>'} manifest={fields['installerSha256']}"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        default=str(Path(__file__).resolve().parents[1]),
        help="Repository root to validate.",
    )
    args = parser.parse_args()
    root = Path(args.root).resolve()

    try:
        manifest = load_manifest(root)
        fields = validate_manifest_fields(manifest)
        validate_bootstrap(root)
        validate_published_installer(fields)
    except CheckError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1

    print(
        "PASS: public stable manifest and bootstrap match the published "
        f"installer for v{fields['version']}."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
