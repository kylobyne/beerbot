import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class ConfigImportTests(unittest.TestCase):
    def test_import_without_token_does_not_create_runtime_directories(self):
        project_root = Path(__file__).resolve().parents[1]
        environment = os.environ.copy()
        environment.pop("BOT_TOKEN", None)
        environment["PYTHONPATH"] = str(project_root)

        with tempfile.TemporaryDirectory() as working_directory:
            result = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    "import config; import database; print(config.TOKEN)",
                ],
                cwd=working_directory,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), "None")
            self.assertFalse(Path(working_directory, "sqlite3").exists())
            self.assertFalse(Path(working_directory, "sqlite3_backups").exists())


if __name__ == "__main__":
    unittest.main()
