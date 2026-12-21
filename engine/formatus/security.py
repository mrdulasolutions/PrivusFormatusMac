import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import tempfile

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

KEY = "f3d4369aff4f6665118f6ca23b72e09cbd45e5edc4caa388ef77d42c71f7b246"
APPROVED = Path(__file__).with_name("approved.json")
PACK = json.loads(APPROVED.read_bytes())
GIB = 1024**3


class Stop(Exception):
    """Safe to show to the operator."""


def require(ok, reason):
    if not ok:
        raise Stop(reason)


def offline():
    os.umask(0o077)
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1",
                      DO_NOT_TRACK="1", TOKENIZERS_PARALLELISM="false", HF_HUB_DISABLE_IMPLICIT_TOKEN="1")

    def audit(event, args):
        if event in {"socket.connect", "socket.bind", "socket.getaddrinfo", "socket.sendto"}:
            raise PermissionError("Strict Offline")
    sys.addaudithook(audit)


def local(path):
    p = Path(path)
    require(p.is_absolute() and ".." not in p.parts and p != Path("/") and p.resolve(strict=True) == p,
            "Select a local file or folder directly. Links are disabled.")
    require(not {"Mobile Documents", "CloudStorage", ".ssh", ".aws", ".gnupg"}.intersection(p.parts),
            "Choose a private local folder.")
    if sys.platform == "darwin":
        require(p.stat().st_dev == Path.home().stat().st_dev, "Only local volumes are allowed.")
    return p


def checked(p, limit):
    local(p)
    st = p.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and 0 < st.st_size <= limit,
            "File is empty, linked, too large or unsupported.")
    return os.fdopen(os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb")


def digest(p):
    with checked(p, GIB) as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def write(p, obj):
    with tempfile.NamedTemporaryFile(dir=p.parent, delete=False) as f:
        f.write((obj if isinstance(obj, str) else json.dumps(obj, sort_keys=True, allow_nan=False)).encode())
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, p)


def verify(folder):
    local(folder)
    require({p.name for p in folder.iterdir() if p.name != ".DS_Store"} == set(PACK["files"]) | {"manifest.json"},
            "Select the complete approved pack without extra files.")
    with checked(folder / "manifest.json", 16384) as f:
        require(f.read() == APPROVED.read_bytes(), "Unapproved model manifest.")
    payload = PACK.copy()
    signature = bytes.fromhex(payload.pop("signature"))
    Ed25519PublicKey.from_public_bytes(bytes.fromhex(KEY)).verify(signature, json.dumps(payload, sort_keys=True).encode())
    for name, spec in PACK["files"].items():
        p = folder / name
        require(p.stat().st_size == spec["size"] and digest(p) == spec["sha256"], "Pack integrity check failed.")
    return folder


def install(folder, root):
    verify(folder)
    dest = root / "base"
    if dest.exists():
        return verify(dest)
    require(shutil.disk_usage(root).free > 6 * GIB, "Free at least 6 GiB before importing.")
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        stage = Path(tmp) / "base"
        stage.mkdir()
        for name in [*PACK["files"], "manifest.json"]:
            with checked(folder / name, GIB) as src, (stage / name).open("xb") as out:
                shutil.copyfileobj(src, out)
        verify(stage)
        stage.rename(dest)
    return dest
