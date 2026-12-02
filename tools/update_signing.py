#!/usr/bin/env python3
"""
WeldEngineAI Güncelleme Paketleri İçin Ed25519 Anahtar Yönetimi ve Detached İmzalama Aracı.
(HYDRO tools/update_signing.py yapısından uyarlanmıştır.)

Alt komutlar:
  generate              Anahtar çifti üretir (~/.config/weldengine/update_signing_key.pem)
  sign <artefakt>       <artefakt>.sig ve <artefakt>.sha256.txt dosyalarını üretir
  verify <artefakt> <sig> --pubkey <b64>  İmzayı doğrular
  fingerprint           Mevcut özel anahtarın public SHA-256 parmak izini yazdırır
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import os
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

DEFAULT_KEY_PATH = Path.home() / ".config" / "weldengine" / "update_signing_key.pem"
KEY_PATH_ENV = "WPS_UPDATE_SIGNING_KEY"
SIGNATURE_BYTES = 64
PUBLIC_KEY_BYTES = 32


class SigningError(RuntimeError):
    """İmzalama / anahtar doğrulama hatası."""


def _crypto():
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
    return serialization, Ed25519PrivateKey, Ed25519PublicKey


def resolve_key_path(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit).expanduser()
    env_val = os.environ.get(KEY_PATH_ENV, "").strip()
    return Path(env_val).expanduser() if env_val else DEFAULT_KEY_PATH


def public_key_bytes(private_key) -> bytes:
    serialization, _, _ = _crypto()
    return private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )


def fingerprint(public_bytes: bytes) -> str:
    digest = hashlib.sha256(public_bytes).hexdigest().upper()
    return ":".join(digest[i:i + 2] for i in range(0, len(digest), 2))


def write_private_key(path: Path, pem: bytes, *, force: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not force:
        raise SigningError(f"Anahtar zaten mevcut: {path} (--force ile üzerine yazılabilir)")
    tmp = path.with_name(f".{path.name}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(pem)
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()
    os.chmod(path, 0o600)


def sign_artifact(artifact_path: Path, key_path: Path) -> tuple[Path, Path]:
    serialization, _, _ = _crypto()
    if not artifact_path.is_file():
        raise SigningError(f"Artefakt bulunamadı: {artifact_path}")
    if not key_path.is_file():
        raise SigningError(f"Özel anahtar bulunamadı: {key_path}")
    priv = serialization.load_pem_private_key(key_path.read_bytes(), password=None)
    data = artifact_path.read_bytes()
    sig_b64 = base64.b64encode(priv.sign(data)).decode("ascii")
    sig_path = artifact_path.with_name(f"{artifact_path.name}.sig")
    sig_path.write_text(sig_b64 + "\n", encoding="utf-8")

    sha_hex = hashlib.sha256(data).hexdigest().lower()
    sha_path = artifact_path.with_name(f"{artifact_path.name}.sha256.txt")
    sha_path.write_text(f"{sha_hex}  {artifact_path.name}\n", encoding="utf-8")
    return sig_path, sha_path


def verify_artifact(artifact_path: Path, sig_path: Path, pubkey_b64: str) -> None:
    from backend.services.updater import UpdateError, verify_ed25519_signature
    try:
        verify_ed25519_signature(artifact_path, sig_path.read_bytes(), pubkey_b64)
    except UpdateError as exc:
        raise SigningError(str(exc)) from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="WeldEngineAI Ed25519 güncelleme imzalama aracı")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_gen = sub.add_parser("generate")
    p_gen.add_argument("--key", default=None)
    p_gen.add_argument("--force", action="store_true")

    p_sign = sub.add_parser("sign")
    p_sign.add_argument("artifact")
    p_sign.add_argument("--key", default=None)

    p_ver = sub.add_parser("verify")
    p_ver.add_argument("artifact")
    p_ver.add_argument("signature")
    p_ver.add_argument("--pubkey", required=True)

    p_fp = sub.add_parser("fingerprint")
    p_fp.add_argument("--key", default=None)

    args = parser.parse_args(argv)
    serialization, Ed25519PrivateKey, _ = _crypto()

    if args.cmd == "generate":
        key_path = resolve_key_path(args.key)
        priv = Ed25519PrivateKey.generate()
        pem = priv.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
        write_private_key(key_path, pem, force=args.force)
        pub_b = public_key_bytes(priv)
        print(f"KEY_PATH={key_path}")
        print(f"PUBLIC_KEY={base64.b64encode(pub_b).decode('ascii')}")
        print(f"FINGERPRINT={fingerprint(pub_b)}")
        return 0

    if args.cmd == "sign":
        sig_p, sha_p = sign_artifact(Path(args.artifact), resolve_key_path(args.key))
        print(f"SIGNED={sig_p}")
        print(f"CHECKSUM={sha_p}")
        return 0

    if args.cmd == "verify":
        verify_artifact(Path(args.artifact), Path(args.signature), args.pubkey)
        print("OK")
        return 0

    if args.cmd == "fingerprint":
        key_path = resolve_key_path(args.key)
        priv = serialization.load_pem_private_key(key_path.read_bytes(), password=None)
        pub_b = public_key_bytes(priv)
        print(fingerprint(pub_b))
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
