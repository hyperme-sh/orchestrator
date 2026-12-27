"""Exercise latest publication for a current build and a stale retry."""
from pathlib import Path
import subprocess
import tempfile

script = Path(__file__).with_name("publish-runtime.sh")
mock = """
docker() {
  if [[ $1 == login ]]; then cat >/dev/null; fi
  echo "$*" >> "$CALLS"
}
gh() { echo "$MAIN"; }
source "$1"
"""
with tempfile.TemporaryDirectory() as directory:
    calls = Path(directory) / "calls"
    for main in ("a" * 40, "b" * 40):
        calls.write_text("")
        subprocess.run(["bash", "-c", mock, "test", str(script)], check=True, env={
            "GITHUB_REPOSITORY": "example/repo", "GITHUB_SHA": "a" * 40,
            "MAIN": main, "GITHUB_ACTOR": "test", "GH_TOKEN": "fixture",
            "RUNNER_TEMP": directory, "GITHUB_STEP_SUMMARY": directory + "/summary",
            "CALLS": str(calls), "VERSION_TAG": "v0.1.5", "EXISTING_VERSION": "true",
        })
        assert (":latest" in calls.read_text()) == (main == "a" * 40)
