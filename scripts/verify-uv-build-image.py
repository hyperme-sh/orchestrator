#!/usr/bin/env python3
"""Verify the Dockerfile uv tag resolves to the authorized ghcr.io digest."""
from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request

AUTHORIZED_TAG = "0.13.17"
AUTHORIZED_INDEX_DIGEST = "sha256:8378047194bd6f361220fb1a9af9cebb3f348ae967f2c7d5997d47fc3dd64fe9"
COPY_LINE = re.compile(
    r"^COPY --from=ghcr\.io/astral-sh/uv:(?P<tag>\S+) /uv /usr/local/bin/uv$",
    re.MULTILINE,
)


def ghcr_manifest_digest(repository: str, reference: str) -> str:
    query = urllib.parse.urlencode({"service": "ghcr.io", "scope": f"repository:{repository}:pull"})
    with urllib.request.urlopen(f"https://ghcr.io/token?{query}", timeout=30) as response:
        token = json.load(response)["token"]
    request = urllib.request.Request(
        f"https://ghcr.io/v2/{repository}/manifests/{reference}",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.list.v2+json",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        digest = response.headers.get("Docker-Content-Digest")
        if not digest:
            raise ValueError("GHCR response missing Docker-Content-Digest")
        return digest


def main() -> None:
    from pathlib import Path

    dockerfile = Path(__file__).resolve().parents[1] / "Dockerfile"
    match = COPY_LINE.search(dockerfile.read_text())
    if match is None:
        raise ValueError("Dockerfile is missing the authorized uv COPY --from line")
    tag = match.group("tag")
    if tag != AUTHORIZED_TAG:
        raise ValueError(f"Dockerfile uv tag {tag} differs from authorized {AUTHORIZED_TAG}")
    observed = ghcr_manifest_digest("astral-sh/uv", tag)
    if observed != AUTHORIZED_INDEX_DIGEST:
        raise ValueError(f"ghcr.io/astral-sh/uv:{tag} resolves to {observed}, expected {AUTHORIZED_INDEX_DIGEST}")
    print(f"Verified ghcr.io/astral-sh/uv:{tag} at {observed}")


if __name__ == "__main__":
    main()