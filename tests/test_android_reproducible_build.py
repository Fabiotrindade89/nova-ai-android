"""Offline regression for the deterministic Android build inputs."""
import os
from pathlib import Path
import contextlib
import importlib.util
import io
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools/normalize_build_mtimes.py"
EPOCH = 1796051890
tool = None
if SCRIPT.is_file():
    _spec = importlib.util.spec_from_file_location("normalize_build_mtimes", SCRIPT)
    tool = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(tool)
SHIPPED = "Developer build tooling not shipped in installed runtime"


@unittest.skipUnless(tool is not None, SHIPPED)
class NormalizeMtimesTests(unittest.TestCase):
    def run_tool(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = tool.main(["normalize_build_mtimes.py", *args])
        return type("Result", (), {"returncode": code, "stderr": out.getvalue()})

    def test_sets_every_mtime_and_skips_git(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pkg").mkdir()
            (root / "pkg/a.py").write_text("x")
            (root / ".git").mkdir()
            (root / ".git/HEAD").write_text("ref")
            os.utime(root / ".git/HEAD", (5, 5))
            os.utime(root / "pkg/a.py", (7, 7))
            result = self.run_tool(str(root), str(EPOCH))
            self.assertEqual(result.returncode, 0, result.stderr)
            for path in (root, root / "pkg", root / "pkg/a.py"):
                self.assertEqual(int(path.stat().st_mtime), EPOCH, path)
            self.assertEqual(int((root / ".git/HEAD").stat().st_mtime), 5)

    def test_two_trees_with_different_mtimes_converge(self):
        with TemporaryDirectory() as tmp:
            roots = [Path(tmp) / "a", Path(tmp) / "b"]
            for n, root in enumerate(roots):
                root.mkdir()
                (root / "m.py").write_text("x")
                os.utime(root / "m.py", (1000 + n * 999, 1000 + n * 999))
                self.assertEqual(self.run_tool(str(root), str(EPOCH)).returncode, 0)
            self.assertEqual({int((r / "m.py").stat().st_mtime) for r in roots}, {EPOCH})

    def test_does_not_follow_symlinks(self):
        with TemporaryDirectory() as tmp, TemporaryDirectory() as outside:
            target = Path(outside) / "t.txt"
            target.write_text("x")
            os.utime(target, (9, 9))
            root = Path(tmp)
            (root / "link").symlink_to(target)
            self.assertEqual(self.run_tool(str(root), str(EPOCH)).returncode, 0)
            self.assertEqual(int(target.stat().st_mtime), 9)

    def test_rejects_invalid_epoch(self):
        with TemporaryDirectory() as tmp:
            self.assertEqual(self.run_tool(tmp, "abc").returncode, 2)
            self.assertEqual(self.run_tool(tmp).returncode, 2)


@unittest.skipUnless(tool is not None, SHIPPED)
class BuildWiringTests(unittest.TestCase):
    def test_gradle_sorts_and_verifies_build_json(self):
        text = (ROOT / "android-prototype/app/build.gradle").read_text()
        for needle in ("build.json", "new TreeMap", "sorted != original", "GradleException"):
            self.assertIn(needle, text)

    def test_workflows_normalize_before_gradle(self):
        for name in ("android-independent.yml", "android-reproducibility.yml"):
            text = (ROOT / ".github/workflows" / name).read_text()
            self.assertIn("SOURCE_DATE_EPOCH", text, name)
            self.assertLess(text.index("normalize_build_mtimes.py"), text.index("gradle -p"), name)

    def test_candidate_workflow_is_unsigned_secretless_and_normalized(self):
        text = (ROOT / ".github/workflows/android-candidate.yml").read_text()
        for forbidden in ("secrets.", "gh release", "apksigner", "contents: write", "keytool"):
            self.assertNotIn(forbidden, text)
        self.assertLess(text.index("normalize_build_mtimes.py"), text.index("gradle -p"))
        self.assertIn("check_notices.py", text)

    def test_candidate_regression_step_cannot_be_masked_by_a_pipe(self):
        text = (ROOT / ".github/workflows/android-candidate.yml").read_text()
        step = text.split("- name: Run offline regression")[1].split("- name:")[0]
        self.assertIn("shell: bash", step)
        self.assertIn("set -euo pipefail", step)
        self.assertLess(step.index("set -euo pipefail"), step.index("run_tests.py"))

    def test_candidate_apk_upload_is_gated_and_not_in_the_evidence_bundle(self):
        text = (ROOT / ".github/workflows/android-candidate.yml").read_text()
        self.assertEqual(text.count("upload-artifact@"), 2)
        gated = text.split("Upload the unsigned APK")[1]
        self.assertIn("vars.NOVA_CANDIDATE_APK_UPLOAD == 'true'", gated)
        self.assertIn("path: apk-private/", gated)
        evidence = text.split("Upload hashes, logs and notices")[1].split("Upload the unsigned APK")[0]
        self.assertIn("path: bundle/", evidence)
        self.assertNotIn('cp "$RUNNER_TEMP/u2.apk" "$out', text)

    def test_candidate_collect_step_has_no_errexit_blind_and_lists(self):
        """`a && b` hides a failure of `a` from errexit; each command must stand alone."""
        step = (ROOT / ".github/workflows/android-candidate.yml").read_text().split("- name: Collect bundle")[1].split("- name:")[0]
        self.assertIn("set -euo pipefail", step)
        for line in step.splitlines():
            if line.strip().startswith(("unzip ", "cp ", "git archive")):
                self.assertNotIn("&&", line, line)
                self.assertNotIn("||", line, line)
        self.assertIn('unzip -q -o "$RUNNER_TEMP/u2.apk"', step)

    def test_reproducibility_workflow_has_no_secrets_or_release(self):
        text = (ROOT / ".github/workflows/android-reproducibility.yml").read_text()
        for forbidden in ("secrets.", "gh release", "apksigner", "contents: write"):
            self.assertNotIn(forbidden, text)


if __name__ == "__main__":
    unittest.main()
