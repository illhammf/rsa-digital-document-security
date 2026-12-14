
import tempfile
import unittest

from pathlib import Path

from src.file_manager import (
    get_file_category,
    validate_file,
    get_supported_extensions,
    get_file_information,
)


class TestFileManager(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.base_dir = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def create_file(self, filename):
        file_path = self.base_dir / filename
        file_path.write_bytes(b"Contoh dokumen untuk pengujian")
        return file_path

    def test_text_category(self):
        file_path = self.create_file("dokumen.txt")
        self.assertEqual(get_file_category(file_path), "Dokumen")

    def test_image_category(self):
        file_path = self.create_file("foto.png")
        self.assertEqual(get_file_category(file_path), "Gambar")

    def test_audio_category(self):
        file_path = self.create_file("rekaman.mp3")
        self.assertEqual(get_file_category(file_path), "Audio")

    def test_video_category(self):
        file_path = self.create_file("video.mp4")
        self.assertEqual(get_file_category(file_path), "Video")

    def test_unsupported_extension(self):
        file_path = self.create_file("program.exe")

        with self.assertRaises(ValueError):
            get_file_category(file_path)

    def test_missing_file(self):
        file_path = self.base_dir / "tidak_ada.txt"

        with self.assertRaises(FileNotFoundError):
            validate_file(file_path)

    def test_file_information(self):
        file_path = self.create_file("dokumen.pdf")

        information = get_file_information(file_path)

        self.assertEqual(information["filename"], "dokumen.pdf")
        self.assertEqual(information["category"], "Dokumen")
        self.assertGreater(information["size_bytes"], 0)

    def test_supported_extensions(self):
        extensions = get_supported_extensions()

        self.assertIn(".txt", extensions)
        self.assertIn(".png", extensions)
        self.assertIn(".mp3", extensions)
        self.assertIn(".mp4", extensions)


if __name__ == "__main__":
    unittest.main()
