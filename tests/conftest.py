"""Shared pytest setup.

Every test runs against a temporary keys/ and storage/ folder, so running the
suite never touches the real RSA keys or activity log of the application.
"""

import pytest

import src.key_manager as key_manager
import src.rsa_manager as rsa_manager
import src.services.activity_service as activity_service


@pytest.fixture(autouse=True, scope="session")
def isolated_storage(tmp_path_factory):
    root = tmp_path_factory.mktemp("isolated_storage")
    keys_dir = root / "keys"

    patches = {
        rsa_manager: {
            "KEYS_DIR": keys_dir,
            "PRIVATE_KEY_PATH": keys_dir / "private_key.pem",
            "PUBLIC_KEY_PATH": keys_dir / "public_key.pem",
        },
        key_manager: {
            "KEYS_DIR": keys_dir,
            "KEY_PAIRS_DIR": keys_dir / "key_pairs",
            "REGISTRY_PATH": keys_dir / "key_registry.json",
            "LEGACY_PRIVATE_KEY": keys_dir / "private_key.pem",
            "LEGACY_PUBLIC_KEY": keys_dir / "public_key.pem",
        },
        activity_service: {
            "ACTIVITY_PATH": root / "storage" / "activity.json",
        },
    }

    with pytest.MonkeyPatch.context() as monkeypatch:
        for module, attributes in patches.items():
            for name, value in attributes.items():
                monkeypatch.setattr(module, name, value)
        yield root
