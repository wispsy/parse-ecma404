"""Build, inspect, and install exact candidate distributions without uploading."""

import argparse
import email.parser
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import venv
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "parse_ecma404"
NAME = "parse-ecma404"
MODULES = {
    path.name
    for path in (ROOT / "src" / PACKAGE).iterdir()
    if path.is_file() and path.suffix in {".py", ".typed"}
}


def run(*args, cwd=ROOT):
    subprocess.run([str(arg) for arg in args], cwd=cwd, check=True)


def metadata(raw, project):
    message = email.parser.BytesParser().parsebytes(raw)
    expected_fields = (
        ("Name", NAME),
        ("Version", project["version"]),
        ("Requires-Python", ">=3.14"),
        ("Summary", project["description"]),
        ("Description-Content-Type", "text/markdown"),
        ("License-Expression", "MIT"),
        ("License-File", "LICENSE"),
    )
    for key, expected in expected_fields:
        assert message.get_all(key) == [expected], (key, message.get_all(key))
    assert [item.strip() for item in message["Keywords"].split(",")] == project["keywords"]
    expected_urls = [f"{label}, {url}" for label, url in project["urls"].items()]
    assert message.get_all("Project-URL") == expected_urls
    assert message.get_all("Classifier") == project["classifiers"]
    assert not message.get_all("Requires-Dist"), "Runtime dependencies are forbidden."
    description = message.get_payload(decode=True).decode("utf-8").strip()
    assert description == (ROOT / project["readme"]).read_text().strip()
    allowed_links = (
        f"https://github.com/wispsy/{NAME}",
        "https://github.com/wispsy/evok",
    )
    assert all(
        link.startswith(allowed_links)
        for link in re.findall(r"\]\(([^)]+)\)", description)
    )


def wheel_files(path, version, project):
    info = f"{PACKAGE}-{version}.dist-info"
    expected = {
        f"{PACKAGE}/{name}" for name in MODULES
    } | {
        f"{info}/{name}"
        for name in ("METADATA", "WHEEL", "RECORD", "licenses/LICENSE")
    }
    with zipfile.ZipFile(path) as archive:
        files = [name for name in archive.namelist() if not name.endswith("/")]
        assert len(files) == len(set(files)) and set(files) == expected, files
        result = {name: archive.read(name) for name in files}
    for name in MODULES:
        assert result[f"{PACKAGE}/{name}"] == (
            ROOT / "src" / PACKAGE / name
        ).read_bytes(), name
    metadata(result[f"{info}/METADATA"], project)
    assert result[f"{info}/licenses/LICENSE"] == (ROOT / "LICENSE").read_bytes()
    return result


def installed(artifact, work, name, version):
    environment = work / name
    venv.EnvBuilder(with_pip=True).create(environment)
    python = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    run(
        python,
        "-m",
        "pip",
        "--isolated",
        "--disable-pip-version-check",
        "install",
        "--index-url",
        "https://pypi.org/simple/",
        "--no-deps",
        artifact,
        cwd=work,
    )
    run(python, "-m", "pip", "check", cwd=work)
    probe = (
        "import importlib.metadata as m, pathlib, sys, parse_ecma404; "
        f"assert m.version({NAME!r}) == {version!r}; "
        f"assert not m.requires({NAME!r}); "
        "assert pathlib.Path(parse_ecma404.__file__).is_relative_to(pathlib.Path(sys.prefix)); "
        "assert pathlib.Path(parse_ecma404.__file__).with_name('py.typed').is_file(); "
        "assert not any(k in sys.modules for k in ('peaches','evok','evok_build'))"
    )
    run(python, "-I", "-c", probe, cwd=work)
    run(
        python,
        "-I",
        "-W",
        "error::ResourceWarning",
        "-m",
        "unittest",
        "discover",
        "-s",
        work / "tests",
        "-v",
        cwd=work,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag")
    parser.add_argument(
        "--ev",
        type=Path,
        default=Path(sys.executable).with_name("ev.exe" if os.name == "nt" else "ev"),
    )
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument(
        "--receipt",
        type=Path,
        help="Record an artifact receipt bound to a clean source commit.",
    )
    args = parser.parse_args()
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    version = project["version"]
    if project["dependencies"]:
        parser.error("Runtime dependencies are forbidden.")
    if args.tag and args.tag != f"v{version}":
        parser.error("Tag does not match the package version.")
    if args.output_dir and args.output_dir.exists() and any(args.output_dir.iterdir()):
        parser.error("Output directory must be new or empty.")

    source_sha = None
    if args.receipt:
        status = subprocess.check_output(
            ["git", "status", "--porcelain", "--untracked-files=all"],
            cwd=ROOT,
            text=True,
        )
        if status:
            parser.error("An exact-commit receipt requires a clean worktree.")
        source_sha = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()

    with tempfile.TemporaryDirectory(prefix=f"{NAME}-distribution-") as directory:
        work = Path(directory)
        artifacts = work / "artifacts"
        run(args.ev, "build", "--backend", "declared", "--dist", artifacts, ".")
        wheel = artifacts / f"{PACKAGE}-{version}-py3-none-any.whl"
        source = artifacts / f"{PACKAGE}-{version}.tar.gz"
        original_wheel = wheel_files(wheel, version, project)

        prefix = f"{PACKAGE}-{version}"
        expected = {
            f"{prefix}/src/{PACKAGE}/{name}" for name in MODULES
        } | {
            f"{prefix}/{name}"
            for name in ("pyproject.toml", project["readme"], "LICENSE", "PKG-INFO")
        } | {f"{prefix}/README.md"}
        for folder in ("docs", "scripts", "tests"):
            expected |= {
                f"{prefix}/{path.relative_to(ROOT).as_posix()}"
                for path in (ROOT / folder).rglob("*")
                if path.is_file() and "__pycache__" not in path.parts
            }
        with tarfile.open(source) as archive:
            files = [member.name for member in archive.getmembers() if member.isfile()]
            assert len(files) == len(set(files)) and set(files) == expected, files
            assert all(
                member.isfile() or member.isdir() for member in archive.getmembers()
            ), "Links are forbidden."
            metadata(archive.extractfile(f"{prefix}/PKG-INFO").read(), project)
            assert archive.extractfile(f"{prefix}/LICENSE").read() == (
                ROOT / "LICENSE"
            ).read_bytes()
            for name in MODULES:
                assert archive.extractfile(
                    f"{prefix}/src/{PACKAGE}/{name}"
                ).read() == (ROOT / "src" / PACKAGE / name).read_bytes()
            archived_project = tomllib.loads(
                archive.extractfile(f"{prefix}/pyproject.toml").read().decode()
            )
            assert archived_project == tomllib.loads((ROOT / "pyproject.toml").read_text())
            archive.extractall(work / "source", filter="data")

        rebuilt = work / "rebuilt"
        run(
            args.ev,
            "build",
            "--backend",
            "declared",
            "--dist",
            rebuilt,
            work / "source" / prefix,
        )
        assert wheel_files(rebuilt / wheel.name, version, project) == original_wheel, (
            "Source rebuild differs."
        )
        shutil.copytree(
            ROOT / "tests", work / "tests", ignore=shutil.ignore_patterns("__pycache__")
        )
        installed(wheel, work, "wheel-install", version)
        installed(source, work, "source-install", version)

        receipts = {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in (wheel, source)
        }
        report = {"version": version, "sha256": receipts}
        if source_sha:
            report["commit"] = source_sha
            args.receipt.parent.mkdir(parents=True, exist_ok=True)
            args.receipt.write_text(
                json.dumps(report, indent=2) + "\n", encoding="utf-8"
            )
        if args.output_dir:
            args.output_dir.mkdir(parents=True, exist_ok=True)
            for path in (wheel, source):
                shutil.copy2(path, args.output_dir / path.name)
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
