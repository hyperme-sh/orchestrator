#!/usr/bin/env bash
# Verify a registry runtime ref identifies the expected main commit.
set -euo pipefail

ref=${1:?registry ref required}
expected_sha=${2:?expected source revision required}
[[ "$expected_sha" =~ ^[a-f0-9]{40}$ ]]

export DOCKER_CONFIG
DOCKER_CONFIG=$(mktemp -d "${RUNNER_TEMP:-/tmp}/runtime-revision.XXXXXX")
trap 'docker image rm "$ref" >/dev/null 2>&1 || true; rm -rf -- "$DOCKER_CONFIG"' EXIT

if [[ -n "${GH_TOKEN:-}" ]]; then
  printf '%s\n' "$GH_TOKEN" | docker login ghcr.io --username "${GITHUB_ACTOR:-github-actions}" --password-stdin
fi
docker pull "$ref"
revision=$(docker image inspect "$ref" --format '{{index .Config.Labels "org.opencontainers.image.revision"}}')
[[ "$revision" == "$expected_sha" ]]
printf 'Verified %s is commit %s\n' "$ref" "$revision"