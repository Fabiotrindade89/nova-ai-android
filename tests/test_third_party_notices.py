"""Offline checks that mandatory third-party notices are present and reconciled."""
import importlib.util
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools/check_notices.py"
REQ = ROOT / "docs/distribution/notice-requirements.json"
NOTICES = ROOT / "docs/distribution/third-party-notices"
SHIPPED = "Developer notice tooling not shipped in installed runtime"
tool = None
if TOOL.is_file() and REQ.is_file():
    spec = importlib.util.spec_from_file_location("check_notices", TOOL)
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)


def fake_apk(path, overrides=None, drop=(), modules=("_md5", "_decimal", "_ssl")):
    shipped = {p.name: p.read_bytes() for p in NOTICES.iterdir() if p.is_file()}
    shipped.update(overrides or {})
    for name in drop:
        shipped.pop(name, None)
    stdlib = io.BytesIO()
    with ZipFile(stdlib, "w") as z:
        for m in modules:
            z.writestr(f"{m}.cpython-314-aarch64-linux-android.so", b"x")
    with ZipFile(path, "w") as apk:
        for name, data in shipped.items():
            apk.writestr(f"assets/licenses/{name}", data)
        apk.writestr("assets/chaquopy/stdlib-arm64-v8a.imy", stdlib.getvalue())
        apk.writestr("lib/arm64-v8a/libnova_local.so", b"x")


@unittest.skipUnless(tool is not None, SHIPPED)
class NoticeReconciliationTests(unittest.TestCase):
    def run_check(self, **kw):
        with TemporaryDirectory() as tmp:
            apk = Path(tmp) / "a.apk"
            fake_apk(apk, **kw)
            return tool.check(apk)

    def test_complete_set_passes(self):
        self.assertEqual(self.run_check(), [])

    def test_missing_hacl_notice_is_detected(self):
        errors = self.run_check(drop=("HACL-STAR-MIT.txt",))
        self.assertTrue(any("hacl-star" in e and "missing" in e for e in errors), errors)

    def test_index_mention_does_not_satisfy_hacl(self):
        index = (NOTICES / "THIRD-PARTY-NOTICES.md").read_text(encoding="utf-8")
        self.assertIn("HACL", index)
        errors = self.run_check(drop=("HACL-STAR-MIT.txt",))
        self.assertTrue(errors)

    def test_truncated_hacl_text_is_detected(self):
        text = (NOTICES / "HACL-STAR-MIT.txt").read_text(encoding="utf-8")
        cut = text.split("Permission is hereby granted")[0].encode()
        errors = self.run_check(overrides={"HACL-STAR-MIT.txt": cut})
        self.assertTrue(any("lacks required text" in e or "differs" in e for e in errors), errors)

    def test_unmapped_payload_is_detected(self):
        errors = self.run_check(modules=("_md5", "_brandnewmodule"))
        self.assertTrue(any("_brandnewmodule" in e for e in errors), errors)

    def test_hacl_text_is_exact_mit_with_both_copyrights(self):
        text = (NOTICES / "HACL-STAR-MIT.txt").read_text(encoding="utf-8")
        for needle in ("MIT License", "Copyright (c) 2016-2022 INRIA, CMU and Microsoft Corporation",
                       "Copyright (c) 2022-2023 HACL* Contributors", "8ba599b2f6c9701b3dc961db895b0856a2210f76"):
            self.assertIn(needle, text)

    def test_every_notice_file_named_in_map_exists(self):
        for c in json.loads(REQ.read_text(encoding="utf-8"))["components"]:
            if c["notice"]:
                self.assertTrue((NOTICES / c["notice"]).is_file(), c["id"])


if __name__ == "__main__":
    unittest.main()
