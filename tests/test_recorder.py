import os
from pathlib import Path
import platform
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
            ["bash", str(self.scripts.relative_to(self.root) / "record.sh"), *args],
            cwd=self.root, env={**self.env, **env}, capture_output=True, text=True,
        )

    def test_relative_path_ignores_exported_cdpath(self):
        result = self.record("--list", CDPATH=".:/tmp")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "--list\n")

    def test_missing_compiler_prints_setup_instructions(self):
        tools = self.root / "tools"
        tools.mkdir()
        for name in ("bash", "dirname", "uname", "cat", "shasum", "cut"):
            (tools / name).symlink_to(shutil.which(name))
        result = self.record("--list", PATH=str(tools))
        self.assertEqual(result.returncode, 127, result.stderr)
        self.assertIn("xcode-select --install", result.stderr)
        self.assertIn("macOS 14.2", result.stderr)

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
        self.assertIn("xcode-select --install", failure.stderr)
        self.assertFalse(list((self.root / "cache dir").rglob("build.*")))
        self.assertEqual(self.record("--list").stdout, "--list\n")

    def test_only_stale_recorder_files_are_pruned_after_a_successful_build(self):
        cache = self.root / "cache dir" / "ableton-ear"
        old = cache / (platform.machine() + "-" + "a" * 64)
        other = cache / ("other-" + "b" * 64)
        old.mkdir(parents=True)
        other.mkdir()
        stale = [old / "ableton-ear", old / "build.01234567"]
        untouched = [old / "notes", other / "ableton-ear"]
        for path in stale + untouched:
            path.touch()
            os.utime(path, (1, 1))
        recent = old / "build.abcdefgh"
        recent.touch()
        os.utime(old, (1, 1))
        os.utime(other, (1, 1))
        self.assertEqual(self.record("--list", FAIL_BUILD="1").returncode, 42)
        self.assertTrue(all(path.exists() for path in stale))
        self.record("--list").check_returncode()
        self.assertFalse(any(path.exists() for path in stale))
        self.assertTrue(all(path.exists() for path in [*untouched, recent]))
