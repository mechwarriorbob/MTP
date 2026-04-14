#!/usr/bin/env python3
"""
create_p7b.py
=============
Creates a PKCS7 (.p7b) certificate chain file from a PEM certificate.
Requires: pip install cryptography

Usage: python create_p7b.py <cert.pem> <output.p7b>
"""
import sys
from pathlib import Path

def main():
    if len(sys.argv) != 3:
        print("Usage: python create_p7b.py <cert.pem> <output.p7b>", file=sys.stderr)
        sys.exit(1)

    pem_path = Path(sys.argv[1])
    p7b_path = Path(sys.argv[2])

    try:
        from cryptography import x509
        from cryptography.hazmat.primitives.serialization import Encoding
        from cryptography.hazmat.primitives.serialization.pkcs7 import (
            serialize_certificates,
        )
    except ImportError:
        print("[ERROR] 'cryptography' library not installed.", file=sys.stderr)
        print("  Run: pip install cryptography", file=sys.stderr)
        sys.exit(1)

    pem_data = pem_path.read_bytes()
    cert = x509.load_pem_x509_certificate(pem_data)

    # serialize_certificates creates a PKCS7 SignedData structure with certs only
    p7b_data = serialize_certificates([cert], Encoding.DER)

    p7b_path.write_bytes(p7b_data)
    print(f"  [OK] Created {p7b_path.name} ({len(p7b_data)} bytes)")


if __name__ == "__main__":
    main()
