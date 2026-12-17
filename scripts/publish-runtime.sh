#!/usr/bin/env bash
set -euo pipefail

repository="ghcr.io/hyperme-sh/hypermesh-orchestrator/runtime"
version="$repository:$VERSION_TAG"
digest=${EXISTING_DIGEST:-}
export DOCKER_CONFIG
DOCKER_CONFIG=$(mktemp -d "$RUNNER_TEMP/ghcr-publish.XXXXXX")
trap 'rm -rf -- "$DOCKER_CONFIG"' EXIT
printf '%s\n' "$GH_TOKEN" | docker login ghcr.io --username "$GITHUB_ACTOR" --password-stdin

manifest_digest() {
  docker buildx imagetools inspect "$1" --format '{{.Manifest.Digest}}'
}

if [[ -n "$digest" ]]; then
  bash scripts/verify-runtime-revision.sh "$version" "$GITHUB_SHA"
else
  docker tag "$BUILT_REF" "$version"
  docker push "$version"
  digest=$(manifest_digest "$version")
  docker pull "$version"
  [[ "$(docker image inspect "$version" --format '{{.Id}}')" == "$BUILT_ID" ]]
  [[ "$(docker image inspect "$version" --format '{{index .Config.Labels "org.opencontainers.image.revision"}}')" == "$GITHUB_SHA" ]]
  docker image rm "$version" >/dev/null 2>&1 || true
fi
[[ "$digest" =~ ^sha256:[a-f0-9]{64}$ && "$(manifest_digest "$version")" == "$digest" ]]
descendants=$(git tag --contains "$GITHUB_SHA" --list 'v*')
if ! grep -Fxv "$VERSION_TAG" <<< "$descendants" | grep -E '^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$' >/dev/null; then
  docker buildx imagetools create --prefer-index=false --tag "$repository:latest" "$repository@$digest"
  [[ "$(manifest_digest "$repository:latest")" == "$digest" ]]
fi
printf 'digest=%s\n' "$digest" >> "$GITHUB_OUTPUT"
printf 'Published runtime %s (%s)\n' "$version" "$digest" >> "$GITHUB_STEP_SUMMARY"