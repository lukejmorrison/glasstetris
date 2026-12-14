"""Integration tests for install.sh using temp HOME and a local bare upstream."""

import os
import shutil
import subprocess
import tempfile
import textwrap
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INSTALL_SH = os.path.join(REPO_ROOT, "install.sh")


class InstallShTest(unittest.TestCase):
    def setUp(self):
        self._home = tempfile.mkdtemp(prefix="glasstetris-home-")
        self._work = tempfile.mkdtemp(prefix="glasstetris-work-")
        self._bin = os.path.join(self._work, "bin")
        os.makedirs(self._bin, exist_ok=True)
        self._log = os.path.join(self._work, "stub.log")
        for name, body in (
            (
                "omarchy",
                textwrap.dedent(
                    """\
                    #!/usr/bin/env bash
                    echo "omarchy $*" >> "$STUB_LOG"
                    exit 0
                    """
                ),
            ),
            (
                "qs",
                textwrap.dedent(
                    """\
                    #!/usr/bin/env bash
                    echo "qs $*" >> "$STUB_LOG"
                    exit 0
                    """
                ),
            ),
            (
                "sclang",
                textwrap.dedent(
                    """\
                    #!/usr/bin/env bash
                    echo "sclang invoked" >> "$STUB_LOG"
                    exit 0
                    """
                ),
            ),
        ):
            path = os.path.join(self._bin, name)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(body.replace("$STUB_LOG", self._log))
            os.chmod(path, 0o755)

        self.bare = os.path.join(self._work, "upstream.git")
        subprocess.check_call(["git", "init", "--bare", self.bare])
        self.content = os.path.join(self._work, "content")
        shutil.copytree(REPO_ROOT, self.content, ignore=shutil.ignore_patterns(".git"))
        subprocess.check_call(["git", "init"], cwd=self.content)
        subprocess.check_call(
            ["git", "-c", "user.name=Test", "-c", "user.email=t@test", "add", "-A"],
            cwd=self.content,
        )
        subprocess.check_call(
            [
                "git",
                "-c",
                "user.name=Test",
                "-c",
                "user.email=t@test",
                "commit",
                "-m",
                "seed",
            ],
            cwd=self.content,
        )
        subprocess.check_call(
            ["git", "branch", "-M", "main"],
            cwd=self.content,
        )
        subprocess.check_call(
            ["git", "remote", "add", "origin", self.bare],
            cwd=self.content,
        )
        subprocess.check_call(["git", "push", "-u", "origin", "main"], cwd=self.content)
        self.dest = os.path.join(self._home, ".config", "omarchy", "plugins", "tonydeagle.tetris")
        self.env = {
            **os.environ,
            "HOME": self._home,
            "PATH": f"{self._bin}:{os.environ.get('PATH', '')}",
            "GLASSTETRIS_REPO": self.bare,
            "GLASSTETRIS_DIR": self.dest,
            "GLASSTETRIS_BRANCH": "main",
            "GLASSTETRIS_SKIP_SC": "1",
            "STUB_LOG": self._log,
        }

    def tearDown(self):
        shutil.rmtree(self._home, ignore_errors=True)
        shutil.rmtree(self._work, ignore_errors=True)

    def run_install(self, extra_env=None):
        env = {**self.env, **(extra_env or {})}
        return subprocess.run(
            ["bash", INSTALL_SH],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_fresh_clone_enables_and_prints_sha(self):
        result = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertTrue(os.path.isdir(os.path.join(self.dest, ".git")))
        self.assertIn("Installed revision:", result.stdout)
        self.assertIn("sudo pacman -S --needed supercollider", result.stdout)
        with open(self._log, encoding="utf-8") as handle:
            log = handle.read()
        self.assertIn("omarchy plugin enable tonydeagle.tetris", log)

    def test_rerun_fast_forwards_after_upstream_commit(self):
        self.run_install()
        marker = os.path.join(self.content, "UPDATED.txt")
        with open(marker, "w", encoding="utf-8") as handle:
            handle.write("v2\n")
        subprocess.check_call(["git", "add", "UPDATED.txt"], cwd=self.content)
        subprocess.check_call(
            ["git", "-c", "user.name=Test", "-c", "user.email=t@test", "commit", "-m", "v2"],
            cwd=self.content,
        )
        subprocess.check_call(["git", "push", "origin", "main"], cwd=self.content)
        result = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertTrue(os.path.isfile(os.path.join(self.dest, "UPDATED.txt")))

    def test_dirty_tracked_file_refuses_and_leaves_file(self):
        self.run_install()
        dirty = os.path.join(self.dest, "README.md")
        with open(dirty, "a", encoding="utf-8") as handle:
            handle.write("\nlocal edit\n")
        result = self.run_install()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("uncommitted tracked changes", result.stderr + result.stdout)
        with open(dirty, encoding="utf-8") as handle:
            self.assertIn("local edit", handle.read())

    def test_non_git_destination_is_refused(self):
        os.makedirs(self.dest, exist_ok=True)
        with open(os.path.join(self.dest, "README.md"), "w", encoding="utf-8") as handle:
            handle.write("not a repo")
        result = self.run_install()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not a git repository", result.stderr + result.stdout)

    def test_matching_remote_named_github_is_used(self):
        self.run_install()
        subprocess.check_call(["git", "remote", "rename", "origin", "github"], cwd=self.dest)
        marker = os.path.join(self.content, "GITHUB.txt")
        with open(marker, "w", encoding="utf-8") as handle:
            handle.write("via github remote\n")
        subprocess.check_call(["git", "add", "GITHUB.txt"], cwd=self.content)
        subprocess.check_call(
            ["git", "-c", "user.name=Test", "-c", "user.email=t@test", "commit", "-m", "github"],
            cwd=self.content,
        )
        subprocess.check_call(["git", "push", "origin", "main"], cwd=self.content)
        result = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertTrue(os.path.isfile(os.path.join(self.dest, "GITHUB.txt")))

    def test_diverged_local_main_on_feature_branch_refuses_and_stays_put(self):
        self.run_install()
        with open(os.path.join(self.dest, "LOCAL_MAIN.txt"), "w", encoding="utf-8") as handle:
            handle.write("only local\n")
        subprocess.check_call(["git", "add", "LOCAL_MAIN.txt"], cwd=self.dest)
        subprocess.check_call(
            [
                "git",
                "-c",
                "user.name=Test",
                "-c",
                "user.email=t@test",
                "commit",
                "-m",
                "local main",
            ],
            cwd=self.dest,
        )
        subprocess.check_call(["git", "switch", "-c", "feature/local"], cwd=self.dest)
        with open(os.path.join(self.dest, "feature.txt"), "w", encoding="utf-8") as handle:
            handle.write("stay\n")
        subprocess.check_call(["git", "add", "feature.txt"], cwd=self.dest)
        subprocess.check_call(
            [
                "git",
                "-c",
                "user.name=Test",
                "-c",
                "user.email=t@test",
                "commit",
                "-m",
                "feature",
            ],
            cwd=self.dest,
        )
        feature_sha = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=self.dest, text=True
        ).strip()
        marker = os.path.join(self.content, "UPSTREAM_ONLY.txt")
        with open(marker, "w", encoding="utf-8") as handle:
            handle.write("upstream\n")
        subprocess.check_call(["git", "add", "UPSTREAM_ONLY.txt"], cwd=self.content)
        subprocess.check_call(
            [
                "git",
                "-c",
                "user.name=Test",
                "-c",
                "user.email=t@test",
                "commit",
                "-m",
                "upstream",
            ],
            cwd=self.content,
        )
        subprocess.check_call(["git", "push", "origin", "main"], cwd=self.content)
        result = self.run_install()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("diverged", result.stderr + result.stdout)
        self.assertEqual(
            subprocess.check_output(
                ["git", "branch", "--show-current"], cwd=self.dest, text=True
            ).strip(),
            "feature/local",
        )
        self.assertEqual(
            subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.dest, text=True).strip(),
            feature_sha,
        )
        self.assertFalse(os.path.isfile(os.path.join(self.dest, "UPSTREAM_ONLY.txt")))

    def test_local_feature_branch_stays_when_updating_from_other_branch(self):
        self.run_install()
        subprocess.check_call(["git", "switch", "-c", "feature/local"], cwd=self.dest)
        with open(os.path.join(self.dest, "feature.txt"), "w", encoding="utf-8") as handle:
            handle.write("stay\n")
        subprocess.check_call(["git", "add", "feature.txt"], cwd=self.dest)
        subprocess.check_call(
            [
                "git",
                "-c",
                "user.name=Test",
                "-c",
                "user.email=t@test",
                "commit",
                "-m",
                "feature",
            ],
            cwd=self.dest,
        )
        feature_sha = subprocess.check_output(
            ["git", "rev-parse", "feature/local"], cwd=self.dest, text=True
        ).strip()
        result = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        still_on_main = (
            subprocess.check_output(
                ["git", "branch", "--show-current"], cwd=self.dest, text=True
            ).strip()
            == "main"
        )
        self.assertTrue(still_on_main)
        subprocess.check_call(["git", "switch", "feature/local"], cwd=self.dest)
        self.assertEqual(
            subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.dest, text=True).strip(),
            feature_sha,
        )
        self.assertTrue(os.path.isfile(os.path.join(self.dest, "feature.txt")))

    def test_untracked_pycache_does_not_block_update(self):
        self.run_install()
        cache = os.path.join(self.dest, "audioflo", "__pycache__")
        os.makedirs(cache, exist_ok=True)
        with open(os.path.join(cache, "junk.pyc"), "wb") as handle:
            handle.write(b"\x00")
        marker = os.path.join(self.content, "CACHE_OK.txt")
        with open(marker, "w", encoding="utf-8") as handle:
            handle.write("ok\n")
        subprocess.check_call(["git", "add", "CACHE_OK.txt"], cwd=self.content)
        subprocess.check_call(
            ["git", "-c", "user.name=Test", "-c", "user.email=t@test", "commit", "-m", "cache"],
            cwd=self.content,
        )
        subprocess.check_call(["git", "push", "origin", "main"], cwd=self.content)
        result = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertTrue(os.path.isfile(os.path.join(self.dest, "CACHE_OK.txt")))


if __name__ == "__main__":
    unittest.main()