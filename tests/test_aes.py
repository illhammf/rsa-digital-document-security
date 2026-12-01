
import unittest

from cryptography.exceptions import InvalidTag

from src.aes_manager import (
    generate_aes_key,
    encrypt_data,
    decrypt_data
)


class TestAESManager(unittest.TestCase):

    def setUp(self):
        self.key = generate_aes_key()

        self.plaintext = (
            b"RSA Digital Document Security - "
            b"Testing AES-256-GCM"
        )

        (
            self.nonce,
            self.ciphertext,
            self.tag
        ) = encrypt_data(self.plaintext, self.key)

    def test_key_generation(self):
        self.assertEqual(len(self.key), 32)

    def test_encryption_and_decryption(self):
        decrypted = decrypt_data(
            self.nonce,
            self.ciphertext,
            self.tag,
            self.key
        )

        self.assertEqual(decrypted, self.plaintext)

    def test_ciphertext_tampering(self):
        modified = bytearray(self.ciphertext)
        modified[0] ^= 1

        with self.assertRaises(InvalidTag):
            decrypt_data(
                self.nonce,
                bytes(modified),
                self.tag,
                self.key
            )

    def test_wrong_key(self):
        wrong_key = generate_aes_key()

        with self.assertRaises(InvalidTag):
            decrypt_data(
                self.nonce,
                self.ciphertext,
                self.tag,
                wrong_key
            )

    def test_wrong_nonce(self):
        wrong_nonce = bytearray(self.nonce)
        wrong_nonce[0] ^= 1

        with self.assertRaises(InvalidTag):
            decrypt_data(
                bytes(wrong_nonce),
                self.ciphertext,
                self.tag,
                self.key
            )


if __name__ == "__main__":
    unittest.main()
