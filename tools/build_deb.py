#!/usr/bin/python3
"""Construire un paquet Debian indépendant de l’architecture, sans droits root."""

import hashlib
import os
import runpy
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "patrimoine"
PACKAGING = ROOT / "packaging"
VERSION = runpy.run_path(str(APP / "__init__.py"))["__version__"]


def install(source, target, mode=0o644):
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    target.chmod(mode)


def build():
    os.umask(0o022)
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    output = dist / f"patrimoine_{VERSION}_all.deb"
    with TemporaryDirectory() as temp:
        stage = Path(temp) / "patrimoine"
        share = stage / "usr/share"
        for path in [*APP.glob("*.py"), APP / "patrimoine.svg"]:
            install(path, share / "patrimoine/patrimoine" / path.name)
        install(PACKAGING / "patrimoine", stage / "usr/bin/patrimoine", 0o755)
        install(PACKAGING / "patrimoine.desktop", share / "applications/patrimoine.desktop")
        install(APP / "patrimoine.svg", share / "icons/hicolor/scalable/apps/patrimoine.svg")
        doc = share / "doc/patrimoine"
        install(ROOT / "LICENSE", doc / "copyright")
        (doc / "LICENSE").symlink_to("copyright")
        install(ROOT / "README.md", doc / "README.md")
        for path in (ROOT / "docs").glob("*.png"):
            install(path, doc / "docs" / path.name)
        size = sum((p.stat().st_size + 1023) // 1024 for p in stage.rglob("*"))
        control = (PACKAGING / "control").read_text(encoding="utf-8")
        (stage / "DEBIAN").mkdir()
        (stage / "DEBIAN/control").write_text(control.format(version=VERSION, size=size), encoding="utf-8")
        # Une date stable rend les paquets reproductibles, y compris depuis une archive.
        epoch = int(os.environ.get("SOURCE_DATE_EPOCH", "1704067200"))
        for path in [stage, *stage.rglob("*")]:
            os.utime(path, (epoch, epoch), follow_symlinks=False)
        subprocess.run(
            ["dpkg-deb", "--root-owner-group", "-Zxz", "--build", str(stage), str(output)],
            env=dict(os.environ, SOURCE_DATE_EPOCH=str(epoch)),
            check=True,
        )
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    (dist / "SHA256SUMS").write_text(f"{digest}  {output.name}\n", encoding="ascii")
    print(output, digest)


if __name__ == "__main__":
    build()
