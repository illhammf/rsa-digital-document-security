
import unittest

from cryptography.exceptions import InvalidKey
from src.rsa_manager import (
    generate_key_pair,
    load_private_key,
    load_public_key,
    encrypt_text,
    decrypt_text
)


class TestRSAManager(unittest.TestCase):

    PASSWORD = "PasswordRSA2026"

    @classmethod
    def setUpClass(cls):
        generate_key_pair(cls.PASSWORD)

        cls.private_key = load_private_key(cls.PASSWORD)
        cls.public_key = load_public_key()

    def test_key_generation(self):
        self.assertIsNotNone(self.private_key)
        self.assertIsNotNone(self.public_key)

    def test_encryption_and_decryption(self):
        plaintext = "Belajar Algoritma RSA"

        ciphertext = encrypt_text(
            plaintext,
            self.public_key
        )

        decrypted = decrypt_text(
            ciphertext,
            self.private_key
        )

        self.assertEqual(decrypted, plaintext)

    def test_wrong_password(self):
        with self.assertRaises((ValueError, TypeError, InvalidKey)):
            load_private_key("PasswordSalah2026")


if __name__ == "__main__":
    unittest.main()
