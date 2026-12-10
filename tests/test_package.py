import unittest
import zipfile

from helpers import ROOT, VERSION, TempDirTestCase

import package_skills as pkg
import skills_lib as lib
import validate_skills as v


class PackagingTests(TempDirTestCase):
    def build(self, name="dist"):
        out = self.tmp / name
        pkg.build(out, VERSION)
        return out

    def test_build_verifies_clean(self):
        self.assertEqual(pkg.verify(self.build(), VERSION), [])

    def test_archives_are_reproducible(self):
        a, b = self.build("a"), self.build("b")
        self.assertEqual((a / "SHA256SUMS").read_text(), (b / "SHA256SUMS").read_text())

    def test_every_skill_archive_carries_the_complete_license(self):
        out = self.build()
        license_text = (ROOT / "LICENSE").read_text()
        self.assertIn("Permission is hereby granted", license_text)
        for skill_dir in lib.discover_skill_dirs():
            with zipfile.ZipFile(str(out / ("%s-%s.zip" % (skill_dir.name, VERSION)))) as archive:
                self.assertEqual(archive.read(skill_dir.name + "/LICENSE.txt").decode(), license_text)

    def test_upstream_attribution_is_packaged(self):
        out = self.build()
        with zipfile.ZipFile(str(out / ("omeka-s-blueprints-%s.zip" % VERSION))) as archive:
            names = archive.namelist()
            self.assertIn("omeka-s-blueprints/THIRD_PARTY_NOTICES.txt", names)
            self.assertIn("omeka-s-blueprints/assets/schema/LICENSE-omeka-s-blueprints.txt", names)
            self.assertIn(
                "omeka-contrib" if False else "omeka-s-contrib contributors",
                archive.read("omeka-s-blueprints/THIRD_PARTY_NOTICES.txt").decode(),
            )
        with zipfile.ZipFile(str(out / ("omeka-s-skills-%s.zip" % VERSION))) as archive:
            notices = archive.read("THIRD_PARTY_NOTICES.txt").decode()
            self.assertIn("blueprint-schema.json", notices)
            self.assertIn("Permission is hereby granted", notices)
            self.assertEqual(archive.read("LICENSE").decode(), (ROOT / "LICENSE").read_text())

    def test_extracted_skill_archive_validates_alone(self):
        out = self.build()
        target = self.tmp / "extract" / "skills"
        target.mkdir(parents=True)
        with zipfile.ZipFile(str(out / ("omeka-s-rest-api-%s.zip" % VERSION))) as archive:
            archive.extractall(str(target))
            for info in archive.infolist():  # extractall drops permission bits; restore them like unzip does
                (target / info.filename).chmod((info.external_attr >> 16) & 0o777)
            script = archive.getinfo("omeka-s-rest-api/scripts/omeka_api.py")
            self.assertTrue((script.external_attr >> 16) & 0o111, "scripts keep their executable bit in the archive")
        report = v.Report()
        v.validate_skill(target / "omeka-s-rest-api", VERSION, report, {})
        self.assertEqual(report.errors, [])

    def test_cache_files_are_never_packaged(self):
        tree = self.tmp / "tree" / "demo"
        self.write("tree/demo/SKILL.md", "x")
        self.write("tree/demo/scripts/__pycache__/x.cpython-39.pyc", "x")
        self.write("tree/demo/scripts/y.pyc", "x")
        self.write("tree/demo/scripts/ok.py", "x")
        with zipfile.ZipFile(str(self.tmp / "t.zip"), "w") as archive:
            pkg.add_tree(archive, tree, "demo")
        with zipfile.ZipFile(str(self.tmp / "t.zip")) as archive:
            self.assertEqual(sorted(archive.namelist()), ["demo/SKILL.md", "demo/scripts/ok.py"])

    def test_verify_detects_checksum_tampering(self):
        out = self.build()
        target = out / ("omeka-s-cli-%s.zip" % VERSION)
        target.write_bytes(target.read_bytes() + b"x")
        self.assertTrue(any("checksum mismatch" in p or "not a valid zip" in p for p in pkg.verify(out, VERSION)))

    def test_verify_detects_missing_license(self):
        out = self.build()
        target = out / ("omeka-s-cli-%s.zip" % VERSION)
        with zipfile.ZipFile(str(target)) as src:
            items = [(i, src.read(i)) for i in src.namelist() if not i.endswith("LICENSE.txt")]
        with zipfile.ZipFile(str(target), "w") as dst:
            for name, data in items:
                dst.writestr(name, data)
        import hashlib

        lines = []
        for line in (out / "SHA256SUMS").read_text().splitlines():
            digest, _, name = line.partition("  ")
            lines.append("%s  %s" % (hashlib.sha256((out / name).read_bytes()).hexdigest(), name))
        (out / "SHA256SUMS").write_text("\n".join(lines) + "\n")
        self.assertTrue(any("missing omeka-s-cli/LICENSE.txt" in p for p in pkg.verify(out, VERSION)))

    def test_verify_detects_missing_sums_and_extra_files(self):
        out = self.build()
        (out / "SHA256SUMS").unlink()
        self.assertEqual(pkg.verify(out, VERSION), ["SHA256SUMS is missing"])

    def test_repository_license_copies_are_enforced(self):
        report = v.Report()
        v.check_licenses(report)
        self.assertEqual(report.errors, [])


if __name__ == "__main__":
    unittest.main()
