import runpy
import tempfile
import unittest
from pathlib import Path

check = runpy.run_path(str(Path(__file__).with_name("check-version-policy.py")))["check"]


class PackageVersionTests(unittest.TestCase):
    def validate(self, version):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "pyproject.toml").write_text(f'[project]\nversion = "{version}"\n')
            (root / "VERSION").write_text(version.rsplit(".", 1)[0])

            check(root)

    def test_accepts_semantic_release_versions(self):
        for version in ("0.1.1", "0.1.2", "0.23.99", "0.24.0", "0.25.1", "1.0.0", "12.34.56"):
            with self.subTest(version=version):
                self.validate(version)

    def test_release_allocator_accepts_major_changes(self):
        allocator = Path(__file__).with_name("allocate-release-version.py")
        select_version = runpy.run_path(str(allocator))["select_version"]
        tags = ["v0.24.9", "v1.0.2"]
        self.assertEqual(select_version("1.0", tags, []), ("v1.0.3", False))
        self.assertEqual(select_version("2.0", tags, []), ("v2.0.1", False))
        with self.assertRaises(ValueError):
            select_version("1.00", tags, [])

    def test_invalid_versions(self):
        for version in ("invalid", "0.1", "01.2.3", "1.02.3", "1.2.03", "1.2.3.4"):
            with self.subTest(version=version), self.assertRaises(ValueError):
                self.validate(version)


if __name__ == "__main__":
    unittest.main()
