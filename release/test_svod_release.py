from pathlib import Path
import hashlib
import io
import subprocess
import tarfile
import tempfile
import unittest

from svod_release import (
    Crate, Dep, ReleaseError, archive_checkout, clean_rel_path, guard, make_plan,
    manifest, matching, prepare, requirement, unpack_verified,
)

def row(version, yanked=False):
    return {"vers": version, "yanked": yanked}

def dep(name, req="0.1", kind="dependencies", optional=False, path=None):
    return Dep(name, name, req, path, kind, optional)

def crate(name, version="0.1.0", deps=(), publish=True):
    return Crate(name, version, Path("Cargo.toml"), publish, list(deps))

def git(root, *args):
    subprocess.run(["git", "-C", str(root), *args], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class SemverTests(unittest.TestCase):
    def test_exact_caret_tilde_wildcards(self):
        for req, yes, no in [
            ("0.1", "0.1.9", "0.2.0"), ("0.0.4", "0.0.4", "0.0.5"),
            ("1", "1.99.0", "2.0.0"), ("0", "0.9.9", "1.0.0"),
            ("^0.0", "0.0.9", "0.1.0"), ("~1.2.3", "1.2.9", "1.3.0"),
            ("1.2.*", "1.2.8", "1.3.0"), ("1.*", "1.9.0", "2.0.0"),
            ("=1.2.0", "1.2.0", "1.2.1"),
            (">=1.2.0, <2.0.0", "1.99.0", "2.0.0"),
        ]:
            with self.subTest(req=req):
                self.assertTrue(requirement(req)(yes))
                self.assertFalse(requirement(req)(no))

    def test_fail_closed_unsupported(self):
        for req in ("^1.0.0-beta.1", ">=1", "1.2 || 2", "1.*.2", "", "1.02"):
            with self.subTest(req=req), self.assertRaises(ReleaseError):
                requirement(req)

    def test_yanked_and_prerelease_not_candidates(self):
        self.assertEqual(matching([row("0.1.4", True), row("0.1.3-alpha.1"), row("0.1.2")], "0.1"), [row("0.1.2")])


class PlanTests(unittest.TestCase):
    def graph(self):
        return {
            "svod-a": crate("svod-a", "0.1.1"),
            "svod-b": crate("svod-b", deps=[dep("svod-a")]),
            "svod-c": crate("svod-c", deps=[dep("svod-b")]),
            "svod-other": crate("svod-other"),
        }

    def test_compatible_dependency_change_does_not_force_dependents(self):
        c = self.graph()
        r = make_plan(c, {n: [] for n in c}, {"svod-a"})
        self.assertEqual(r["possible_release_layers"], [["svod-a"]])
        self.assertEqual(r["review_and_test_downstream"], ["svod-b", "svod-c"])
        self.assertEqual(r["additional_prerequisites"], [])

    def test_bootstrap_only_missing_prerequisites(self):
        c = self.graph()
        idx = {n: [] for n in c}
        idx["svod-a"] = [row("0.1.0")]
        r = make_plan(c, idx, {"svod-c"})
        self.assertEqual(r["additional_prerequisites"], ["svod-b"])
        self.assertEqual(r["possible_release_layers"], [["svod-b"], ["svod-c"]])

    def test_disabled_crate_and_dependent_blocked(self):
        c = self.graph()
        c["svod-b"].publish = False
        r = make_plan(c, {n: [] for n in c}, {"svod-c"})
        self.assertEqual(r["possible_release_layers"], [["svod-a"]])
        self.assertEqual(set(r["blocked"]), {"svod-b", "svod-c"})

    def test_optional_and_versioned_dev_dependency_count(self):
        c = self.graph()
        c["svod-b"].deps += [dep("svod-other", "0.1", "dev-dependencies", True)]
        r = make_plan(c, {n: [] for n in c}, {"svod-b"})
        self.assertEqual(r["possible_release_layers"], [["svod-a", "svod-other"], ["svod-b"]])

    def test_versionless_dev_dependency_omitted(self):
        c = self.graph()
        c["svod-b"].deps += [dep("svod-other", None, "dev-dependencies")]
        r = make_plan(c, {n: [] for n in c}, {"svod-b"})
        self.assertNotIn("svod-other", r["additional_prerequisites"])

    def test_incompatible_local_version_flagged_not_forced(self):
        c = self.graph()
        c["svod-a"].version = "0.2.0"
        idx = {n: [] for n in c}
        idx["svod-a"] = [row("0.1.0")]
        r = make_plan(c, idx, {"svod-a"})
        self.assertEqual(r["possible_release_layers"], [["svod-a"]])
        self.assertEqual(r["local_requirement_mismatches"][0]["consumer"], "svod-b")

    def test_existing_version_never_overwritten_even_if_yanked(self):
        c = self.graph()
        idx = {n: [] for n in c}
        idx["svod-a"] = [row("0.1.1", True)]
        r = make_plan(c, idx, {"svod-a"})
        self.assertEqual(r["possible_release_layers"], [])
        self.assertIn("already exists",r["blocked"]["svod-a"][0])

    def test_cycle_reports_blockage(self):
        c = self.graph()
        c["svod-a"].deps = [dep("svod-b")]
        r = make_plan(c, {n: [] for n in c}, {"svod-a"})
        self.assertEqual(set(r["blocked"]), {"svod-a","svod-b"})

    def test_first_publish_cannot_run_in_tag_job(self):
        with self.assertRaisesRegex(ReleaseError, "manual bootstrap"):
            prepare(Path("."), crate("svod-a"), {"svod-a": []}, "push")


class ArchiveTests(unittest.TestCase):
    def payload(self, member=None):
        output=io.BytesIO()
        data=b'[package]\nname="svod-a"\nversion="0.1.0"\n'
        with tarfile.open(fileobj=output,mode="w:gz") as t:
            h=tarfile.TarInfo("svod-a-0.1.0/Cargo.toml")
            h.size=len(data)
            t.addfile(h,io.BytesIO(data))
            if member:
                h=tarfile.TarInfo(member)
                h.size=1
                t.addfile(h,io.BytesIO(b"x"))
        return output.getvalue()

    def test_unpack_only_expected_checksum_and_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            dst=Path(tmp)/"svod-a"
            raw=self.payload()
            with self.assertRaisesRegex(ReleaseError,"SHA256"):
                unpack_verified(raw,dst,"svod-a","0.1.0","0"*64)
            unpack_verified(raw,dst,"svod-a","0.1.0",hashlib.sha256(raw).hexdigest())
            self.assertEqual(manifest(dst/"Cargo.toml").name,"svod-a")
            with self.assertRaisesRegex(ReleaseError,"overwrite"):
                unpack_verified(raw,dst,"svod-a","0.1.0",hashlib.sha256(raw).hexdigest())

    def test_tar_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw=self.payload("svod-a-0.1.0/../../escape")
            with self.assertRaisesRegex(ReleaseError,"Unsafe archive"):
                unpack_verified(raw,Path(tmp)/"svod-a","svod-a","0.1.0",hashlib.sha256(raw).hexdigest())

    def test_staged_path_bounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()/"repo"
            self.assertEqual(clean_rel_path("../svod-a",root,root/"Cargo.toml","svod-a"),root.parent/"svod-a")
            with self.assertRaises(ReleaseError):
                clean_rel_path("../../svod-a",root,root/"Cargo.toml","svod-a")

    def test_archive_excludes_untracked_and_rejects_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            root=base/"repo"
            root.mkdir()
            (root/"Cargo.toml").write_text('[package]\nname="svod-a"\nversion="0.1.0"\n')
            git(root,"init","-b","main")
            git(root,"config","user.email","local@example.test")
            git(root,"config","user.name","Local")
            git(root,"add","Cargo.toml")
            git(root,"commit","-m","fixture")
            (root/"untracked.secret-marker").write_text("synthetic marker")
            stage=base/"stage"
            archive_checkout(root,stage)
            self.assertTrue((stage/"Cargo.toml").is_file())
            self.assertFalse((stage/"untracked.secret-marker").exists())
            self.assertFalse((stage/".git").exists())
            (root/".cargo").mkdir()
            (root/".cargo/config.toml").write_text("# synthetic")
            git(root,"add",".cargo/config.toml")
            git(root,"commit","-m","config")
            with self.assertRaisesRegex(ReleaseError,"Cargo configuration"):
                archive_checkout(root,base/"stage2")

    def test_tag_exact_and_clean(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"Cargo.toml").write_text('[package]\nname="svod-a"\nversion="0.1.0"\n')
            git(root,"init","-b","main")
            git(root,"config","user.email","local@example.test")
            git(root,"config","user.name","Local")
            git(root,"add","Cargo.toml")
            git(root,"commit","-m","fixture")
            git(root,"update-ref","refs/remotes/origin/main","HEAD")
            git(root,"tag","v0.1.0")
            c=manifest(root/"Cargo.toml")
            guard(root,c,"0.1.0","push","refs/tags/v0.1.0")
            with self.assertRaisesRegex(ReleaseError,"tag"):
                guard(root,c,"0.1.0","push","refs/tags/v0.1.1")
            with self.assertRaisesRegex(ReleaseError,"Expected version"):
                guard(root,c,"0.2.0","workflow_dispatch","refs/heads/main")
            (root/"changed").write_text("untracked")
            with self.assertRaisesRegex(ReleaseError,"clean"):
                guard(root,c,"0.1.0","workflow_dispatch","refs/heads/main")

if __name__=="__main__":
    unittest.main()
