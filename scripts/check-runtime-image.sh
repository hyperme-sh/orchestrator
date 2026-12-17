#!/usr/bin/env bash
set -euo pipefail

image="orchestrator:ci-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
docker build --build-arg SOURCE_SHA="$GITHUB_SHA" \
  --build-arg BUILT_AT="$(date -u +%Y-%m-%dT%H:%M:%SZ)" -t "$image" .
docker run --rm --network none "$image" --help >/dev/null
revision=$(docker image inspect "$image" --format '{{index .Config.Labels "org.opencontainers.image.revision"}}')
[[ "$revision" == "$GITHUB_SHA" ]]
image_id=$(docker image inspect "$image" --format '{{.Id}}')
[[ "$image_id" =~ ^sha256:[a-f0-9]{64}$ ]]
if [[ ${1:-} == --build-only ]]; then
  printf 'BUILT_REF=%s\nBUILT_ID=%s\n' "$image" "$image_id" >> "$GITHUB_ENV"
fi