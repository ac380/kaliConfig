"""Install single-command apps from public GitHub repositories."""

import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

import protection

SOURCE = "github-source"
RELEASE = "github-release"
FIELDS = {
    SOURCE: {"repo", "tag", "commit", "build", "target"},
    RELEASE: {"repo", "tag", "asset", "asset_arm64", "member", "sha256"},
}


def validate(app):
    repo = app.get("repo", "")
    if not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+", repo
    ) or repo.split("/")[1] in (".", ".."):
        raise SystemExit("Expected a GitHub repo in owner/project format")
    if "version" in app:
        raise SystemExit("GitHub entries use tag or source commit instead of version")
    tag = app.get("tag")
    if tag and (
        not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9._+/-]*", tag)
        or ".." in tag
        or "//" in tag
    ):
        raise SystemExit(f"Invalid tag for {repo}")
    if app["method"] == SOURCE:
        if "commit" in app and (tag or not re.fullmatch("[0-9a-f]{40}", app["commit"])):
            raise SystemExit("Use either tag or a full 40-character lowercase commit")
        if app.get("build") not in ("python", "go"):
            raise SystemExit("Source builds require build set to python or go")
        if "target" in app and (
            app["build"] != "go"
            or not re.fullmatch(r"\./[A-Za-z0-9_/-]+", app["target"])
        ):
            raise SystemExit("Go target must be a relative path such as ./cmd/app")
    else:
        if "asset_arm64" in app:
            validate(
                {
                    **{k: v for k, v in app.items() if k != "asset_arm64"},
                    "asset": app["asset_arm64"],
                }
            )
        asset = app.get("asset", "")
        for field in ("tag", "version", "arch", "goarch"):
            asset = asset.replace("{" + field + "}", "x")
        if not re.fullmatch(r"[A-Za-z0-9_.+-]+", asset) or asset in (".", ".."):
            raise SystemExit(f"Expected a release asset filename for {repo}")
        if "sha256" in app and not re.fullmatch("[0-9a-f]{64}", app["sha256"]):
            raise SystemExit("Expected a 64-character lowercase sha256")


def architecture():
    machine = platform.machine().lower()
    return {"arm64": "aarch64", "amd64": "x86_64"}.get(machine, machine)


def asset_template(app):
    return (
        app.get("asset_arm64", app["asset"])
        if architecture() == "aarch64"
        else app["asset"]
    )


def asset_name(template, tag):
    arch = architecture()
    goarch = {"x86_64": "amd64", "aarch64": "arm64"}.get(arch, arch)
    return template.format(
        tag=tag, version=tag.removeprefix("v"), arch=arch, goarch=goarch
    )


def copy_binary(archive, name, output, suffix=None):
    # Never extract paths or links supplied by an archive.
    def choose(entries):
        matches = [
            item
            for path, item in entries
            if Path(path).name == output.name
            and (not suffix or ("/" + path).endswith("/" + suffix))
        ]
        if len(matches) != 1:
            raise SystemExit(
                f"Expected exactly one regular file named {output.name} in {name}"
            )
        return matches[0]

    if name.endswith(".zip"):
        with zipfile.ZipFile(archive) as z:
            member = choose(
                (m.filename, m)
                for m in z.infolist()
                if not m.is_dir()
                and (m.external_attr >> 16) & 0o170000 in (0, 0o100000)
            )
            with z.open(member) as src, output.open("xb") as dst:
                shutil.copyfileobj(src, dst)
    elif name.endswith((".tar.gz", ".tgz", ".tar.xz", ".tar.bz2", ".tar")):
        with tarfile.open(archive) as t:
            member = choose((m.name, m) for m in t if m.isfile())
            with t.extractfile(member) as src, output.open("xb") as dst:
                shutil.copyfileobj(src, dst)
    else:
        shutil.copyfile(archive, output)
    output.chmod(0o755)


def release(app, output, work):
    repo = app["repo"]
    endpoint = "tags/" + quote(app["tag"], safe="") if "tag" in app else "latest"
    url = f"https://api.github.com/repos/{repo}/releases/{endpoint}"
    with urlopen(
        Request(url, headers={"Accept": "application/vnd.github+json"}), timeout=30
    ) as response:
        metadata = json.load(response)
    tag = metadata["tag_name"]
    if tag != app.get("tag", tag):
        raise SystemExit("Unexpected GitHub release tag")
    name = asset_name(asset_template(app), tag)
    asset = next((a for a in metadata["assets"] if a["name"] == name), None)
    if not asset:
        raise SystemExit(f"No release asset {name} in {repo} {tag}")
    digest = asset.get("digest") or ""
    expected = app.get("sha256") or (digest[7:] if digest.startswith("sha256:") else "")
    if not re.fullmatch("[0-9a-f]{64}", expected):
        raise SystemExit(f"Missing SHA-256 for {name}. Set sha256 in the catalog.")
    archive = work / "download"
    checksum = hashlib.sha256()
    url = f"https://github.com/{repo}/releases/download/{quote(tag, safe='')}/{quote(name)}"
    with urlopen(url, timeout=90) as response, archive.open("xb") as dst:
        while chunk := response.read(1024 * 1024):
            checksum.update(chunk)
            dst.write(chunk)
    if checksum.hexdigest() != expected:
        raise SystemExit(f"SHA-256 mismatch for {name}")
    copy_binary(archive, name, output, app.get("member"))
    return tag


def build(app, output, work, run, bin_dir):
    src = work / "source"
    ref = "refs/tags/" + app["tag"] if "tag" in app else app.get("commit", "HEAD")
    git = ["git", "-C", src]
    run("git", "init", "-q", src)
    run(
        *git,
        "fetch",
        "--depth=1",
        "--no-tags",
        f"https://github.com/{app['repo']}.git",
        ref,
    )
    run(*git, "checkout", "--detach", "FETCH_HEAD")
    commit = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
    if commit != app.get("commit", commit):
        raise SystemExit("Source commit mismatch")
    if app["build"] == "go":
        run("go", "build", "-o", output, app.get("target", "."), cwd=src)
    else:
        env = output.parent.parent / "venv"
        run(sys.executable, "-m", "venv", env)
        python = env / "bin/python"
        protection.pip_install(run, bin_dir, python, src)
        run(python, "-m", "pip", "check")
        entry = env / "bin" / output.name
        if not entry.is_file() or entry.is_symlink():
            raise SystemExit(f"Missing Python entry point {output.name}")
        output.symlink_to(entry)
    return f"{app['tag']} ({commit[:12]})" if "tag" in app else commit


def install(row, data, bin_dir, run):
    key, _, method, command = row[:4]
    app = row[7]
    root = data / "github" / key
    root.mkdir(parents=True, exist_ok=True)
    link = bin_dir / command
    previous = None
    if os.path.lexists(link):
        old = link.readlink() if link.is_symlink() else None
        if (
            not old
            or old.parent.parent.parent != root
            or old.parent.name != "bin"
            or old.name != command
            or not re.fullmatch("install-[a-z0-9_]+", old.parent.parent.name)
        ):
            raise SystemExit(f"Existing command preserved at {link}")
        previous = old.parent.parent
    # Keep the final environment path stable for Python entry-point shebangs.
    dest = Path(tempfile.mkdtemp(dir=root, prefix="install-"))
    output = dest / "bin" / command
    output.parent.mkdir()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            if method == RELEASE:
                version = release(app, output, work)
            else:
                version = build(app, output, work, run, bin_dir)
            run(output, "--help")
        pending = link.parent / ("." + dest.name)
        pending.symlink_to(output)
        pending.replace(link)
    except BaseException:
        shutil.rmtree(dest, ignore_errors=True)
        raise
    if previous:
        shutil.rmtree(previous, ignore_errors=True)
    return version
