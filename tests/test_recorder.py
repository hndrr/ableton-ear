import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class RecorderTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        skill = Path(__file__).resolve().parents[1] / "skills" / "ableton-ear"
        self.scripts = shutil.copytree(skill, self.root / "installed skill") / "scripts"
        self.env = {
            **os.environ,
            "PATH": f"{self.root}{os.pathsep}{os.environ['PATH']}",
            "XDG_CACHE_HOME": str(self.root / "cache dir"),
        }
        # Stand in for swiftc so these tests never access real audio devices.
        compiler = self.root / "swiftc"
        compiler.write_text("""#!/bin/bash
set -eu
echo build >> builds
while [[ "$1" != -o ]]; do shift; done
if [[ -n "${FAIL_BUILD:-}" ]]; then exit 42; fi
cat > "$2" <<'STUB'
#!/bin/bash
printf '%s\\n' "$@"
STUB
chmod +x "$2"
""")
        compiler.chmod(0o755)

    def record(self, *args, **env):
        return subprocess.run(
            ["bash", str(self.scripts / "record.sh"), *args],
            cwd=self.root, env={**self.env, **env}, capture_output=True, text=True,
        )

    def test_builds_once_per_source_version_and_forwards_arguments(self):
        for args in (["--list"], ["--duration", "6", "--output", "mix A.wav"]):
            result = self.record(*args)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.splitlines(), args)
        builds = self.root / "builds"
        self.assertEqual(builds.read_text().splitlines(), ["build"])
        with (self.scripts / "recorder" / "main.swift").open("a") as source:
            source.write("\n// new version\n")
        self.record("--list").check_returncode()
        self.assertEqual(builds.read_text().splitlines(), ["build", "build"])

    def test_retries_after_failed_build(self):
        failure = self.record("--list", FAIL_BUILD="1")
        self.assertEqual(failure.returncode, 42)
        self.assertFalse(list((self.root / "cache dir").rglob("build.*")))
        self.assertEqual(self.record("--list").stdout, "--list\n")
