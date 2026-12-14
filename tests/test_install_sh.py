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

    def _git(self, *args, cwd=None):
        return subprocess.check_output(["git", *args], cwd=cwd or self.dest, text=True).strip()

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

    def test_feature_branch_refuses_without_changing_branches(self):
        self.run_install()
        main_sha = self._git("rev-parse", "main")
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
        feature_sha = self._git("rev-parse", "HEAD")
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
        combined = result.stderr + result.stdout
        self.assertIn("is on branch feature/local", combined)
        self.assertIn("switch to main", combined)
        self.assertEqual(self._git("branch", "--show-current"), "feature/local")
        self.assertEqual(self._git("rev-parse", "HEAD"), feature_sha)
        self.assertEqual(self._git("rev-parse", "main"), main_sha)
        self.assertFalse(os.path.isfile(os.path.join(self.dest, "UPSTREAM_ONLY.txt")))

    def test_diverged_main_refuses_and_keeps_local_commit(self):
        self.run_install()
        with open(os.path.join(self.dest, "LOCAL_ONLY.txt"), "w", encoding="utf-8") as handle:
            handle.write("local\n")
        subprocess.check_call(["git", "add", "LOCAL_ONLY.txt"], cwd=self.dest)
        subprocess.check_call(
            [
                "git",
                "-c",
                "user.name=Test",
                "-c",
                "user.email=t@test",
                "commit",
                "-m",
                "local",
            ],
            cwd=self.dest,
        )
        local_sha = self._git("rev-parse", "HEAD")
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
        self.assertIn("Could not fast-forward", result.stderr + result.stdout)
        self.assertEqual(self._git("rev-parse", "HEAD"), local_sha)
        self.assertTrue(os.path.isfile(os.path.join(self.dest, "LOCAL_ONLY.txt")))
        self.assertFalse(os.path.isfile(os.path.join(self.dest, "UPSTREAM_ONLY.txt")))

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

    def test_supercollider_no_tty_skips_sudo_and_prints_manual_command(self):
        sc_bin = os.path.join(self._work, "sc-stubs")
        os.makedirs(sc_bin, exist_ok=True)
        sc_log = os.path.join(self._work, "sc-stub.log")
        stubs = {
            "omarchy": textwrap.dedent(
                f"""\
                #!/usr/bin/env bash
                echo "omarchy $*" >> "{sc_log}"
                exit 0
                """
            ),
            "qs": textwrap.dedent(
                f"""\
                #!/usr/bin/env bash
                echo "qs $*" >> "{sc_log}"
                exit 0
                """
            ),
            "pacman": textwrap.dedent(
                f"""\
                #!/usr/bin/env bash
                echo "PACMAN_STUB $*" >> "{sc_log}"
                exit 0
                """
            ),
            "sudo": textwrap.dedent(
                f"""\
                #!/usr/bin/env bash
                echo "SUDO_STUB $*" >> "{sc_log}"
                exit 0
                """
            ),
        }
        for name, body in stubs.items():
            path = os.path.join(sc_bin, name)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(body)
            os.chmod(path, 0o755)

        git_bin = os.path.dirname(shutil.which("git") or "/usr/bin/git")
        minimal_path = os.pathsep.join([sc_bin, git_bin, "/usr/bin", "/bin"])
        env = {k: v for k, v in self.env.items() if k != "GLASSTETRIS_SKIP_SC"}
        env["PATH"] = minimal_path
        result = subprocess.run(
            ["setsid", "-w", "bash", INSTALL_SH],
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        combined = result.stderr + result.stdout
        self.assertIn("sudo pacman -S --needed supercollider", combined)
        with open(sc_log, encoding="utf-8") as handle:
            stub_log = handle.read()
        self.assertNotIn("SUDO_STUB", stub_log)
        self.assertNotIn("PACMAN_STUB", stub_log)

    def test_detached_head_refuses_and_leaves_head_unchanged(self):
        self.run_install()
        detached_sha = self._git("rev-parse", "HEAD")
        subprocess.check_call(["git", "checkout", "--detach", "HEAD"], cwd=self.dest)
        result = self.run_install()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("detached HEAD", result.stderr + result.stdout)
        self.assertEqual(self._git("rev-parse", "HEAD"), detached_sha)
        self.assertEqual(self._git("branch", "--show-current"), "")

    def test_wrong_glasstetris_upstream_url_refuses(self):
        self.run_install()
        other_bare = os.path.join(self._work, "other-upstream.git")
        subprocess.check_call(["git", "init", "--bare", other_bare])
        subprocess.check_call(["git", "remote", "remove", "origin"], cwd=self.dest)
        subprocess.check_call(
            ["git", "remote", "add", "glasstetris-upstream", other_bare], cwd=self.dest
        )
        result = self.run_install()
        self.assertNotEqual(result.returncode, 0)
        combined = result.stderr + result.stdout
        self.assertIn("glasstetris-upstream", combined)
        self.assertIn("installer expects", combined)

    def test_untracked_file_blocks_fast_forward_and_stays_intact(self):
        self.run_install()
        blocking = os.path.join(self.dest, "BLOCK_FF.txt")
        with open(blocking, "w", encoding="utf-8") as handle:
            handle.write("untracked-local\n")
        upstream_file = os.path.join(self.content, "BLOCK_FF.txt")
        with open(upstream_file, "w", encoding="utf-8") as handle:
            handle.write("from-upstream\n")
        subprocess.check_call(["git", "add", "BLOCK_FF.txt"], cwd=self.content)
        subprocess.check_call(
            [
                "git",
                "-c",
                "user.name=Test",
                "-c",
                "user.email=t@test",
                "commit",
                "-m",
                "add block",
            ],
            cwd=self.content,
        )
        subprocess.check_call(["git", "push", "origin", "main"], cwd=self.content)
        result = self.run_install()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Could not fast-forward", result.stderr + result.stdout)
        with open(blocking, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "untracked-local\n")


if __name__ == "__main__":
    unittest.main()