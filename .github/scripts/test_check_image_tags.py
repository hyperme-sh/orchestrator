"""Contract tests for literal image selection rules."""

from pathlib import Path
import runpy
import unittest


CHECKER = runpy.run_path(str(Path(__file__).with_name("check-image-tags.py")))
DIGEST = "sha256:" + "a" * 64


def matching_lines(selector, text):
    return sorted(number for number, value in CHECKER[selector](text.splitlines())
                  if CHECKER["DIGEST"].search(value))


class ImageSelectorTests(unittest.TestCase):
    def test_dockerfile_selectors(self):
        lines = [
            "FROM python:3.13-slim-bookworm AS build",
            f"# FROM python@{DIGEST}",
            f"LABEL org.opencontainers.image.base.digest={DIGEST}",
            f"ARG BASE=python:3.13@{DIGEST}",
            f"ARG RECORDED_DIGEST={DIGEST}",
            "FROM ${BASE}",
            "FROM --platform=$TARGETPLATFORM \\",
            f"    python@{DIGEST}",
            f"COPY --from=registry.example/uv@{DIGEST} /uv /bin/uv",
            "COPY --from=build /app /app",
            f"RUN --mount=type=cache,target=/temp echo {DIGEST}",
        ]
        self.assertEqual(matching_lines("docker_selectors", "\n".join(lines)), [4, 7, 9])

    def test_yaml_selectors(self):
        lines = [
            "services:",
            "  database:",
            "    image: postgres:17",
            f"    recorded_digest: {DIGEST}",
            f"  cache: {{image: 'redis:7@{DIGEST}'}}",
            f"    # image: postgres@{DIGEST}",
            "jobs:",
            "  build:",
            "    container: >-",
            f"      python:3.13@{DIGEST}",
            "    steps:",
            "      - name: |",
            f"          image: alpine@{DIGEST}",
            f"        uses: docker://alpine@{DIGEST}",
            "      - uses: actions/checkout@0123456789abcdef0123456789abcdef01234567",
            "  verify:",
            f"    container: {{image: '{DIGEST}', options: --init}}",
            "    services:",
            f"      postgres: {{image: 'postgres:17@{DIGEST}'}}",
            "  expression:",
            "    container: ghcr.io/${{ format('{0}/{1}', github.repository_owner, 'runtime') }}@" + DIGEST,
        ]
        self.assertEqual(matching_lines("yaml_selectors", "\n".join(lines)), [5, 9, 14, 17, 19, 21])

    def test_workflow_without_image_selectors(self):
        workflow = "jobs: {build: {runs-on: ubuntu-24.04, steps: [{run: echo ready}]}}"
        self.assertEqual(list(CHECKER["yaml_selectors"]([workflow])), [])

    def test_workflow_container_mapping_may_record_digest_provenance(self):
        workflow = (
            "jobs:\n"
            "  build:\n"
            f"    env: {{image: 'python@{DIGEST}'}}\n"
            "    container:\n"
            f"      env: {{BASE_DIGEST: '{DIGEST}'}}\n"
            "      image: python:3.13\n"
        )
        self.assertEqual(matching_lines("yaml_selectors", workflow), [])

    def test_scalar_provenance_and_snippets_do_not_select_images(self):
        yaml = (
            f'x-note: "OCI sample {{image: python@{DIGEST}}}"\n'
            "x-transcript: |\n"
            f"  image: python@{DIGEST}\n"
            f"services: {{api: {{image: python@{DIGEST}}}}}\n"
        )
        self.assertEqual(matching_lines("yaml_selectors", yaml), [4])

    def test_yaml_image_aliases_resolve_to_their_anchor(self):
        compose = (
            f"x-pinned: &runtime python@{DIGEST}\n"
            "x-tagged: &tagged python:3.13\n"
            "services:\n"
            "  api:\n"
            "    image: *runtime\n"
            "  worker: {image: *tagged}\n"
            "  scheduler: {image: *runtime}\n"
        )
        self.assertEqual(matching_lines("yaml_selectors", compose), [5, 7])

if __name__ == "__main__":
    unittest.main()
