"""Exercise the download command without network access."""

import hashlib
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest


class SnapshotTest(unittest.TestCase):
    def test_private_snapshot_still_requires_pinned_bytes(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            scripts = root / "scripts/loc"
            scripts.mkdir(parents=True)
            command = scripts / "download.sh"
            command.write_bytes(Path(__file__).with_name(command.name).read_bytes())
            (scripts / "sources.sha256").write_text(
                hashlib.sha256(b"snapshot").hexdigest() + "  build/dex.sql.gz\n"
            )
            curl = root / "curl"
            curl.write_text("""#!/bin/bash
while [[ $1 != -o ]]; do shift; done
if [[ $3 == https://mirror.example/pinned ]]; then
    printf snapshot > "$2"
else
    printf rotated > "$2"
fi
""")
            curl.chmod(0o755)
            env = dict(os.environ, PATH=f"{root}:{os.environ['PATH']}",
                       LOC_DEX_SNAPSHOT_URL="https://mirror.example/pinned")
            subprocess.run(["bash", command], env=env, check=True, capture_output=True)
            (root / "build/dex.sql.gz").write_bytes(b"rotated")
            result = subprocess.run(["bash", command], env=env, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
