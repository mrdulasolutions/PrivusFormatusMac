"""Sign or verify a development transfer manifest. Pin the public key out of band."""
import hashlib
import json
from pathlib import Path
import sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

stage = Path(sys.argv[2]).resolve(strict=True)
zip_name = "Formatus-0.2.0-arm64.zip"
manifest = stage/"release.json"
signature = stage/"release.sig"


def fingerprint(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Unexpected file type")
    with path.open("rb") as f:
        return {"bytes":path.stat().st_size, "sha256":hashlib.file_digest(f,"sha256").hexdigest()}


def contents():
    return dict(version="0.2.0", build=2, platform="macOS 27 arm64", trust="development",
                files={n:fingerprint(stage/n) for n in [zip_name,"inventory.json","approved.json"]})


if sys.argv[1]=="sign":
    key = Ed25519PrivateKey.generate()
    manifest.write_bytes(json.dumps(contents(),sort_keys=True,indent=2).encode())
    signature.write_bytes(key.sign(manifest.read_bytes()))
    print(key.public_key().public_bytes_raw().hex())
elif sys.argv[1]=="verify":
    public = Ed25519PublicKey.from_public_bytes(bytes.fromhex(sys.argv[3]))
    public.verify(signature.read_bytes(),manifest.read_bytes())
    if json.loads(manifest.read_bytes()) != contents():
        raise SystemExit("Release hash mismatch")
    print("Verified development signature and all payload hashes")
else:
    raise SystemExit("Expected sign or verify")
