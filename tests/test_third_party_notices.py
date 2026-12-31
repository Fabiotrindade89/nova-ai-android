"""Offline checks that mandatory third-party notices are present and reconciled."""
import importlib.util
import io
import json
import shutil
import tarfile
from hashlib import sha256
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


NDK1, NDK2 = b"synthetic ndk notice", b"synthetic ndk toolchain notice"


def make_root(tmp):
    """Copy the real notice set and map, pinning the NDK hashes to synthetic bytes."""
    root = Path(tmp) / "repo"
    shutil.copytree(ROOT / "docs/distribution", root / "docs/distribution")
    shutil.copy(ROOT / "LICENSE", root / "LICENSE")
    shutil.copy(ROOT / "NOTICE.md", root / "NOTICE.md")
    req = json.loads((root / "docs/distribution/notice-requirements.json").read_text(encoding="utf-8"))
    req["generated_notices"]["NDK-r27c-NOTICE"] = "sha256:" + sha256(NDK1).hexdigest()
    req["generated_notices"]["NDK-r27c-NOTICE.toolchain"] = "sha256:" + sha256(NDK2).hexdigest()
    (root / "docs/distribution/notice-requirements.json").write_text(json.dumps(req), encoding="utf-8")
    return root


def zip_bytes(names):
    buf = io.BytesIO()
    with ZipFile(buf, "w") as z:
        for n in names:
            z.writestr(n, b"x")
    return buf.getvalue()


def fake_apk(path, root, overrides=None, drop=(), modules=("_md5", "_decimal", "_ssl"),
             bootstrap=("pkg_resources/_vendor/zipp.pyc", "pkg_resources/_vendor/__init__.pyc")):
    shipped = {p.name: p.read_bytes() for p in (root / "docs/distribution/third-party-notices").iterdir() if p.is_file()}
    shipped.update({"GPL-3.0.txt": (root / "LICENSE").read_bytes(), "PROJECT-NOTICE.md": (root / "NOTICE.md").read_bytes(),
                    "NDK-r27c-NOTICE": NDK1, "NDK-r27c-NOTICE.toolchain": NDK2})
    shipped.update(overrides or {})
    for name in drop:
        shipped.pop(name, None)
    with ZipFile(path, "w") as apk:
        for name, data in shipped.items():
            apk.writestr(f"assets/licenses/{name}", data)
        apk.writestr("assets/chaquopy/stdlib-arm64-v8a.imy",
                     zip_bytes(f"{m}.cpython-314-aarch64-linux-android.so" for m in modules))
        apk.writestr("assets/chaquopy/bootstrap.imy", zip_bytes(bootstrap))
        apk.writestr("assets/chaquopy/requirements-common.imy", zip_bytes(["pypdf/__init__.pyc"]))
        apk.writestr("assets/chaquopy/cacert.pem", b"x")
        apk.writestr("lib/arm64-v8a/libnova_local.so", b"x")


@unittest.skipUnless(tool is not None, SHIPPED)
class NoticeReconciliationTests(unittest.TestCase):
    def run_check(self, **kw):
        with TemporaryDirectory() as tmp:
            root = make_root(tmp)
            apk = Path(tmp) / "a.apk"
            fake_apk(apk, root, **kw)
            return tool.check(apk, root)

    def assertDetected(self, errors, *words):
        self.assertTrue(any(all(w in e for w in words) for e in errors), errors)

    def test_compiler_rt_source_and_license(self):
        archive = NOTICES.parent / "sources/compiler-rt.tar.gz"
        self.assertEqual(sha256(archive.read_bytes()).hexdigest(),
                         "798fbc354945b2e2272df64bd1d840dc1462b54477ed317174ed51fd8cd8648d")
        notice = "LLVM-COMPILER-RT.txt"
        with tarfile.open(archive, "r:gz") as source:
            self.assertEqual(source.extractfile("LICENSE.TXT").read(), (NOTICES / notice).read_bytes())
            for path in ("CMakeLists.txt", "lib/builtins/cpu_model/aarch64.c", "lib/builtins/aarch64/lse.S"):
                self.assertTrue(source.getmember(path).isfile())
        self.assertDetected(self.run_check(drop=(notice,)), "compiler-rt", "missing")

    def test_supplemental_attributions(self):
        text = (NOTICES / "THIRD-PARTY-NOTICES.md").read_text(encoding="utf-8")
        self.assertIn("2018-2023, Microsoft Research, Daan Leijen", text)
        self.assertIn("v1.1.3-source/certifi-2026.10.23.tar.gz", text)
        self.assertIn("LLVM-COMPILER-RT.txt", text)
        components = json.loads(REQ.read_text(encoding="utf-8"))["components"]
        self.assertEqual(next(c for c in components if c["id"] == "karamel-krmllib")["license"], "NOASSERTION")

    def test_complete_set_passes(self):
        self.assertEqual(self.run_check(), [])

    def test_missing_hacl_notice_is_detected(self):
        self.assertDetected(self.run_check(drop=("HACL-STAR-MIT.txt",)), "hacl-star", "missing")

    def test_index_mention_does_not_satisfy_hacl(self):
        index = (NOTICES / "THIRD-PARTY-NOTICES.md").read_text(encoding="utf-8")
        self.assertIn("HACL", index)
        self.assertTrue(self.run_check(drop=("HACL-STAR-MIT.txt",)))

    def test_truncated_hacl_text_is_detected(self):
        text = (NOTICES / "HACL-STAR-MIT.txt").read_text(encoding="utf-8")
        cut = text.split("Permission is hereby granted")[0].encode()
        errors = self.run_check(overrides={"HACL-STAR-MIT.txt": cut})
        self.assertTrue(any("lacks required text" in e or "differs" in e for e in errors), errors)

    def test_unmapped_payload_is_detected(self):
        self.assertDetected(self.run_check(modules=("_md5", "_brandnewmodule")), "_brandnewmodule")

    def test_missing_ndk_notice_is_detected(self):
        self.assertDetected(self.run_check(drop=("NDK-r27c-NOTICE",)), "generated notice missing", "NDK-r27c-NOTICE")

    def test_altered_ndk_notice_is_detected(self):
        self.assertDetected(self.run_check(overrides={"NDK-r27c-NOTICE.toolchain": b"tampered"}), "unexpected hash")

    def test_missing_gpl_text_is_detected(self):
        self.assertDetected(self.run_check(drop=("GPL-3.0.txt",)), "generated notice missing", "GPL-3.0.txt")

    def test_unmapped_embedded_package_is_detected(self):
        errors = self.run_check(bootstrap=("pkg_resources/_vendor/newpkg/mod.pyc",))
        self.assertDetected(errors, "embedded package without notice mapping", "newpkg")

    def test_embedded_package_with_missing_notice_is_detected(self):
        self.assertDetected(self.run_check(drop=("ZIPP-3.7.0-LICENSE",)), "zipp", "missing")

    def test_certifi_notice_required_for_ca_bundle(self):
        self.assertDetected(self.run_check(drop=("CERTIFI-2026.10.23.txt",)), "cacert.pem", "missing")

    def truncated_keeping_sentinel(self, name, sentinel):
        text = (NOTICES / name).read_text(encoding="utf-8")
        end = text.index(sentinel) + len(sentinel)
        cut = text[:end].encode()
        self.assertLess(len(cut), len(text.encode()))
        return cut

    def test_truncated_pypdf_notice_with_sentinel_is_detected(self):
        s = "Copyright (c) 2006-2008, Mathieu Fenniak"
        errors = self.run_check(overrides={"PYPDF-6.21.4.txt": self.truncated_keeping_sentinel("PYPDF-6.21.4.txt", s)})
        self.assertDetected(errors, "pypdf", "differs from repository copy")

    def test_truncated_certifi_notice_with_sentinel_is_detected(self):
        s = "Mozilla Public License"
        errors = self.run_check(overrides={"CERTIFI-2026.10.23.txt": self.truncated_keeping_sentinel("CERTIFI-2026.10.23.txt", s)})
        self.assertDetected(errors, "cacert.pem", "differs from repository copy")

    def test_every_embedded_notice_is_compared_byte_for_byte(self):
        req = json.loads(REQ.read_text(encoding="utf-8"))
        for e in req["embedded"]:
            for nt in e["notices"]:
                with self.subTest(prefix=e["prefix"], file=nt["file"]):
                    cut = self.truncated_keeping_sentinel(nt["file"], nt["sentinel"])
                    errors = self.run_check(overrides={nt["file"]: cut}, bootstrap=(e["prefix"] + "/x.pyc",) if e["archive"] == "bootstrap.imy" else ("pkg_resources/_vendor/zipp.pyc",))
                    self.assertTrue(any("differs from repository copy" in err for err in errors), errors)

    def test_intact_embedded_notices_pass(self):
        self.assertEqual(self.run_check(), [])

    def test_tabler_notice_is_upstream_text(self):
        text = (NOTICES / "TABLER-ICONS.txt").read_text(encoding="utf-8")
        self.assertIn("TORT OR OTHERWISE", text)
        self.assertNotIn("NEGLIGENCE OR OTHERWISE", text)
        self.assertEqual(text, (ROOT / "docs/third_party/TABLER_ICONS_LICENSE.md").read_text(encoding="utf-8"))

    def test_wrong_tabler_wording_is_detected(self):
        text = (NOTICES / "TABLER-ICONS.txt").read_text(encoding="utf-8").replace("TORT OR OTHERWISE", "NEGLIGENCE OR OTHERWISE")
        self.assertDetected(self.run_check(overrides={"TABLER-ICONS.txt": text.encode()}), "tabler-icons")

    def test_missing_karamel_mimalloc_or_tabler_notice_is_detected(self):
        for name, comp in (("KARAMEL-KRMLLIB-NOTICE.txt", "karamel-krmllib"), ("MIMALLOC-2.1.2-LICENSE.txt", "mimalloc"), ("TABLER-ICONS.txt", "tabler-icons")):
            with self.subTest(name):
                self.assertDetected(self.run_check(drop=(name,)), comp, "missing")

    def test_karamel_notice_carries_attribution_and_apache_text(self):
        text = (NOTICES / "KARAMEL-KRMLLIB-NOTICE.txt").read_text(encoding="utf-8")
        for needle in ("Copyright (c) INRIA and Microsoft Corporation. All rights reserved.",
                       "Licensed under the Apache 2.0 and MIT Licenses.", "TERMS AND CONDITIONS FOR USE, REPRODUCTION, AND DISTRIBUTION",
                       "8ba599b2f6c9701b3dc961db895b0856a2210f76", "HACL-STAR-MIT.txt"):
            self.assertIn(needle, text)

    def test_hacl_text_is_exact_mit_with_both_copyrights(self):
        text = (NOTICES / "HACL-STAR-MIT.txt").read_text(encoding="utf-8")
        for needle in ("MIT License", "Copyright (c) 2016-2022 INRIA, CMU and Microsoft Corporation",
                       "Copyright (c) 2022-2023 HACL* Contributors", "8ba599b2f6c9701b3dc961db895b0856a2210f76"):
            self.assertIn(needle, text)

    def test_every_notice_file_named_in_map_exists(self):
        req = json.loads(REQ.read_text(encoding="utf-8"))
        for c in req["components"]:
            if c["notice"]:
                self.assertTrue((NOTICES / c["notice"]).is_file(), c["id"])
        for e in req["embedded"]:
            for nt in e["notices"]:
                self.assertTrue((NOTICES / nt["file"]).is_file(), nt["file"])


if __name__ == "__main__":
    unittest.main()
