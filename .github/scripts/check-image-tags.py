"""Reject literal digest selectors in checked-in container declarations."""

import json
from pathlib import Path
import re
import subprocess
import sys


DIGEST = re.compile(r"(?:@sha256:|(?<![\w:])sha256:[a-f0-9]{64}\b)", re.IGNORECASE)
DOCKER_FROM = re.compile(r"^FROM\s+(?:--\S+\s+)*(\S+)", re.IGNORECASE)
DOCKER_TRANSFER = re.compile(r"^(?:COPY|ADD)\s+(?:--\S+\s+)*?--from(?:=|\s+)([^\s]+)", re.IGNORECASE)
DOCKER_RUN = re.compile(r"^RUN\s+((?:--\S+\s+)+)", re.IGNORECASE)
DOCKER_ARG = re.compile(r"^ARG\s+(\w+)=(.+)", re.IGNORECASE)
VARIABLE = re.compile(r"\$\{?([A-Za-z_][A-Za-z0-9_]*)")
# yq is included on the Ubuntu runner and resolves YAML aliases before selection.
YAML_IMAGES = """
explode(.) |
[
    (
        .services[]?.image,
        .jobs[]?.services[]?.image,
        (.jobs[]?.container | select(kind == "scalar")),
        (.jobs[]?.container | select(kind == "map") | .image),
        ((.jobs[]?.steps[]?.uses, .runs.steps[]?.uses) |
            select(tag == "!!str") | select(test("^docker://")))
    )
    | select(tag == "!!str")
    | [(key | line), .]
]
"""


def docker_instructions(lines):
    start = 1
    instruction = ""
    for number, line in enumerate(lines, 1):
        if line.lstrip().startswith("#"):
            continue
        if not instruction:
            start = number
        if line.rstrip().endswith("\\"):
            instruction += line.rstrip()[:-1] + " "
            continue
        yield start, (instruction + line).strip()
        instruction = ""


def docker_image_operands(instruction):
    if source := DOCKER_FROM.match(instruction) or DOCKER_TRANSFER.match(instruction):
        yield source[1]
    elif run := DOCKER_RUN.match(instruction):
        for flag in run[1].split():
            if flag.startswith("--mount="):
                options = dict(part.split("=", 1) for part in flag[8:].split(",") if "=" in part)
                if value := options.get("from"):
                    yield value


def docker_selectors(lines):
    arguments = []
    variables = set()
    for number, instruction in docker_instructions(lines):
        if argument := DOCKER_ARG.match(instruction):
            arguments.append((number, *argument.groups()))
        for value in docker_image_operands(instruction):
            variables.update(VARIABLE.findall(value))
            yield number, value
    while True:
        referenced = {name for _, key, value in arguments if key in variables for name in VARIABLE.findall(value)}
        if referenced <= variables:
            break
        variables.update(referenced)
    for number, name, value in arguments:
        if name in variables:
            yield number, value


def yaml_selectors(lines):
    documents = subprocess.check_output(
        ["yq", "--output-format=json", "--indent=0", "--no-doc",
         "--yaml-fix-merge-anchor-to-spec", YAML_IMAGES, "-"],
        input="\n".join(lines), text=True,
    )
    for document in documents.splitlines():
        for selection in json.loads(document):
            if selection:
                yield selection

def main():
    files = subprocess.check_output(["git", "ls-files", "-z"], text=True).split("\0")
    failed = False
    for filename in filter(None, files):
        path = Path(filename)
        name = path.name.lower()
        if path.is_symlink():
            continue
        if name.startswith("dockerfile") or name.endswith(".dockerfile"):
            selectors = docker_selectors
        elif path.suffix in {".yaml", ".yml"}:
            selectors = yaml_selectors
        else:
            continue
        for number, selector in selectors(path.read_text(encoding="utf-8").splitlines()):
            if DIGEST.search(selector):
                print(f"{path}:{number}: select the container image with an explicit version or channel tag")
                failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
