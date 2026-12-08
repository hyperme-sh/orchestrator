#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
unset PYTHONPATH UV_NO_SYNC
uv lock --check
uv sync --frozen --python 3.13 --no-build --no-install-project
# Install this checkout explicitly after the locked dependency sync.
uv pip install --python "${UV_PROJECT_ENVIRONMENT:-.venv}/bin/python" --no-deps --editable .
uv run --no-sync pytest
uv run --no-sync pytest -q tests_tools
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
uv build --out-dir "$scratch/dist"
uv run --no-sync python scripts/verify_wheel.py "$scratch/dist"
uv run --no-sync python scripts/export_release_contract.py "$scratch"/dist/*.whl --output "$scratch/contract"
if [[ -n "${RELEASE_CANDIDATE_MANIFEST:-}" ]]; then
  uv run --no-sync python scripts/verify_release_candidate.py "$RELEASE_CANDIDATE_MANIFEST" "$scratch/contract/contract.json" "$scratch/contract/evidence.json" hypermesh-orchestrator
fi
uv export --frozen --no-emit-project --format requirements-txt --output-file "$scratch/requirements.txt" >/dev/null
uv venv --python 3.13 "$scratch/venv"
uv pip sync --python "$scratch/venv/bin/python" --no-build --require-hashes "$scratch/requirements.txt"
uv pip install --python "$scratch/venv/bin/python" --no-deps "$scratch"/dist/*.whl
cp -R tests "$scratch/"
(cd "$scratch" && "$scratch/venv/bin/python" -I -m pytest -c /dev/null tests)
(cd "$scratch" && "$scratch/venv/bin/hypermesh-orchestrator" --help >/dev/null)
# Rebuild from the sdist; a checkout must not supply omitted package files.
uv run --no-sync python - "$scratch" <<'PY'
import pathlib, sys, tarfile
root = pathlib.Path(sys.argv[1])
with tarfile.open(next((root / 'dist').glob('*.tar.gz'))) as archive:
    archive.extractall(root / 'sdist', filter='data')
PY
uv build --wheel "$scratch"/sdist/* --out-dir "$scratch/rebuilt"
uv run --no-sync python scripts/verify_wheel.py "$scratch/rebuilt"
uv run --no-sync python scripts/export_release_contract.py "$scratch"/rebuilt/*.whl --output "$scratch/rebuilt-contract"
cmp "$scratch/contract/contract.json" "$scratch/rebuilt-contract/contract.json"
uv pip install --python "$scratch/venv/bin/python" --no-deps --reinstall "$scratch"/rebuilt/*.whl
(cd "$scratch" && "$scratch/venv/bin/python" -I -m pytest -c /dev/null tests)
(cd "$scratch" && "$scratch/venv/bin/hypermesh-orchestrator" --help >/dev/null)
