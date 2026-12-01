
import tempfile
import unittest

from pathlib import Path
from cryptography.exceptions import InvalidTag

from src.rsa_manager import (
    generate_key_pair,
    load_private_key,
    load_public_key
)

from src.encryption_service import encrypt_document
from src.decryption_service import decrypt_document


class TestDocumentEncryption(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.password = "PasswordRSA2026"

        generate_key_pair(cls.password)

        cls.private_key = load_private_key(cls.password)
        cls.public_key = load_public_key()

    def test_document_encryption_and_decryption(self):

        with tempfile.TemporaryDirectory() as temp_dir:

            base_dir = Path(temp_dir)

            original_file = base_dir / "dokumen.txt"
            encrypted_file = base_dir / "dokumen.rsadoc"
            output_dir = base_dir / "hasil"

            original_content = (
                "Belajar Hybrid Encryption RSA dan AES-256-GCM"
            ).encode("utf-8")

            original_file.write_bytes(original_content)

            # Enkripsi
            result_encryption = encrypt_document(
                original_file,
                encrypted_file,
                self.public_key
            )

            self.assertTrue(result_encryption.exists())

            # Dekripsi
            result_decryption = decrypt_document(
                encrypted_file,
                output_dir,
                self.private_key
            )

            self.assertTrue(result_decryption.exists())

            # Memastikan isi dokumen kembali sama
            self.assertEqual(
                result_decryption.read_bytes(),
                original_content
            )

    def test_wrong_private_key(self):

        with tempfile.TemporaryDirectory() as temp_dir:

            base_dir = Path(temp_dir)

            original_file = base_dir / "dokumen.txt"
            encrypted_file = base_dir / "dokumen.rsadoc"

            original_file.write_text(
                "Pengujian RSA dan AES",
                encoding="utf-8"
            )

            # Enkripsi menggunakan Public Key yang benar
            encrypt_document(
                original_file,
                encrypted_file,
                self.public_key
            )

            # Membuat pasangan kunci lain
            generate_key_pair("PasswordLain2026")

            wrong_private_key = load_private_key(
                "PasswordLain2026"
            )

            with self.assertRaises(ValueError):
                decrypt_document(
                    encrypted_file,
                    base_dir / "hasil",
                    wrong_private_key
                )

            # Mengembalikan pasangan kunci awal
            generate_key_pair(self.password)

    def test_encrypted_file_tampering(self):

        with tempfile.TemporaryDirectory() as temp_dir:

            base_dir = Path(temp_dir)

            original_file = base_dir / "dokumen.txt"
            encrypted_file = base_dir / "dokumen.rsadoc"

            original_file.write_text(
                "Dokumen yang akan diuji",
                encoding="utf-8"
            )

            encrypt_document(
                original_file,
                encrypted_file,
                self.public_key
            )

            # Mengubah isi ciphertext pada paket
            import json
            import base64

            package = json.loads(
                encrypted_file.read_text(encoding="utf-8")
            )

            ciphertext = bytearray(
                base64.b64decode(package["ciphertext"])
            )

            ciphertext[0] ^= 1

            package["ciphertext"] = base64.b64encode(
                ciphertext
            ).decode("ascii")

            encrypted_file.write_text(
                json.dumps(package),
                encoding="utf-8"
            )

            # AES-GCM harus menolak dokumen yang telah diubah
            with self.assertRaises(InvalidTag):
                decrypt_document(
                    encrypted_file,
                    base_dir / "hasil",
                    self.private_key
                )


if __name__ == "__main__":
    unittest.main()
