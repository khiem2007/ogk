import argparse
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import serialization

from agent.net.https import spki_sha256_pin


def main() -> None:
    """Đọc chứng chỉ PEM hoặc DER, trích SPKI và in pin SHA-256 để cấu hình Agent."""
    parser = argparse.ArgumentParser(description="Print a leaf certificate's SHA-256 SPKI pin")
    parser.add_argument("certificate", type=Path, help="PEM or DER certificate file")
    args = parser.parse_args()

    encoded_certificate = args.certificate.read_bytes()
    if encoded_certificate.lstrip().startswith(b"-----BEGIN CERTIFICATE-----"):
        certificate = x509.load_pem_x509_certificate(encoded_certificate)
    else:
        certificate = x509.load_der_x509_certificate(encoded_certificate)
    print(spki_sha256_pin(certificate.public_bytes(serialization.Encoding.DER)))


if __name__ == "__main__":
    main()
