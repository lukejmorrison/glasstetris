"""Integration tests for install.sh using temp HOME and a local bare upstream."""

import hashlib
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
        subprocess.check_call(
            ["git", "symbolic-ref", "HEAD", "refs/heads/main"],
            cwd=self.bare,
        )
        self.dest = os.path.join(self._home, ".config", "omarchy", "plugins", "tonydeagle.tetris")
        self.desktop_path = os.path.join(
            self._home, ".local", "share", "applications", "glass-tetris.desktop"
        )
        self.icon_path = os.path.join(self._home, ".local", "share", "icons", "glass-tetris.svg")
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

    def expected_desktop_text(self):
        home = self._home
        return textwrap.dedent(
            f"""\
            [Desktop Entry]
            Version=1.0
            Type=Application
            Name=Glass Tetris
            Comment=Toggle the Glass Tetris Omarchy desktop widget
            Exec=omarchy-shell tonydeagle.tetris toggle
            Icon={home}/.local/share/icons/glass-tetris.svg
            Terminal=false
            Categories=Game;
            Keywords=tetris;widget;desktop;glass;game;
            """
        )

    def file_sha256(self, path):
        digest = hashlib.sha256()
        with open(path, "rb") as handle:
            for chunk in iter(lambda: handle.read(65536), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def desktop_validate(self):
        return subprocess.run(
            ["desktop-file-validate", self.desktop_path],
            capture_output=True,
            text=True,
            check=False,
        )

    def _git(self, *args, cwd=None):
        return subprocess.check_output(["git", *args], cwd=cwd or self.dest, text=True).strip()

    def test_local_bundle_origin_without_head_rehomes_to_repo(self):
        """Omaplug runs git fetch origin HEAD; a bundle-only origin must become the GitHub remote."""
        self.run_install()
        bundle_path = os.path.join(self._work, "no-head.bundle")
        subprocess.check_call(
            ["git", "bundle", "create", bundle_path, "main"],
            cwd=self.content,
        )
        subprocess.check_call(["git", "remote", "remove", "origin"], cwd=self.dest)
        subprocess.check_call(["git", "remote", "add", "origin", bundle_path], cwd=self.dest)
        subprocess.check_call(["git", "remote", "add", "github", self.bare], cwd=self.dest)
        with self.assertRaises(subprocess.CalledProcessError):
            subprocess.check_call(
                ["git", "fetch", "--quiet", "origin", "HEAD"],
                cwd=self.dest,
            )
        marker = os.path.join(self.content, "BUNDLE_FIX.txt")
        with open(marker, "w", encoding="utf-8") as handle:
            handle.write("after rehome\n")
        subprocess.check_call(["git", "add", "BUNDLE_FIX.txt"], cwd=self.content)
        subprocess.check_call(
            ["git", "-c", "user.name=Test", "-c", "user.email=t@test", "commit", "-m", "bundle"],
            cwd=self.content,
        )
        subprocess.check_call(["git", "push", "origin", "main"], cwd=self.content)
        result = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertEqual(self._git("remote", "get-url", "origin"), self.bare)
        self.assertEqual(self._git("remote", "get-url", "upstream"), bundle_path)
        self.assertEqual(self._git("rev-parse", "--abbrev-ref", "main@{upstream}"), "origin/main")
        subprocess.check_call(
            ["git", "fetch", "--quiet", "origin", "HEAD"],
            cwd=self.dest,
        )
        self.assertTrue(os.path.isfile(os.path.join(self.dest, "BUNDLE_FIX.txt")))

    def test_matching_github_remote_renamed_to_origin_when_origin_missing(self):
        self.run_install()
        subprocess.check_call(["git", "remote", "rename", "origin", "github"], cwd=self.dest)
        remotes = self._git("remote").splitlines()
        self.assertIn("github", remotes)
        self.assertNotIn("origin", remotes)
        marker = os.path.join(self.content, "ORIGIN_FROM_GITHUB.txt")
        with open(marker, "w", encoding="utf-8") as handle:
            handle.write("ok\n")
        subprocess.check_call(["git", "add", "ORIGIN_FROM_GITHUB.txt"], cwd=self.content)
        subprocess.check_call(
            ["git", "-c", "user.name=Test", "-c", "user.email=t@test", "commit", "-m", "og"],
            cwd=self.content,
        )
        subprocess.check_call(["git", "push", "origin", "main"], cwd=self.content)
        result = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertEqual(self._git("remote", "get-url", "origin"), self.bare)
        self.assertNotIn("github", self._git("remote").splitlines())

    def test_unrelated_origin_renamed_to_upstream_and_repo_origin_added(self):
        self.run_install()
        other_bare = os.path.join(self._work, "other-upstream.git")
        subprocess.check_call(["git", "init", "--bare", other_bare])
        subprocess.check_call(["git", "remote", "set-url", "origin", other_bare], cwd=self.dest)
        result = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertEqual(self._git("remote", "get-url", "origin"), self.bare)
        self.assertEqual(self._git("remote", "get-url", "upstream"), other_bare)

    def test_refuses_when_upstream_and_origin_previous_both_taken(self):
        self.run_install()
        other_a = os.path.join(self._work, "slot-upstream.git")
        other_b = os.path.join(self._work, "slot-previous.git")
        subprocess.check_call(["git", "init", "--bare", other_a])
        subprocess.check_call(["git", "init", "--bare", other_b])
        subprocess.check_call(["git", "remote", "set-url", "origin", other_a], cwd=self.dest)
        subprocess.check_call(["git", "remote", "add", "upstream", other_a], cwd=self.dest)
        subprocess.check_call(["git", "remote", "add", "origin-previous", other_b], cwd=self.dest)
        before = self._git("remote", "-v")
        result = self.run_install()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("upstream and origin-previous", result.stderr + result.stdout)
        self.assertEqual(self._git("remote", "-v"), before)

    def test_dirty_tree_refuses_and_leaves_remotes_unchanged(self):
        self.run_install()
        other_bare = os.path.join(self._work, "dirty-other.git")
        subprocess.check_call(["git", "init", "--bare", other_bare])
        subprocess.check_call(["git", "remote", "set-url", "origin", other_bare], cwd=self.dest)
        before = self._git("remote", "-v")
        dirty = os.path.join(self.dest, "README.md")
        with open(dirty, "a", encoding="utf-8") as handle:
            handle.write("\nlocal edit\n")
        result = self.run_install()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("uncommitted tracked changes", result.stderr + result.stdout)
        self.assertEqual(self._git("remote", "-v"), before)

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
        self.assertEqual(self._git("remote", "get-url", "origin"), self.bare)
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

        tool_bin = os.path.join(self._work, "install-tool-bin")
        os.makedirs(tool_bin, exist_ok=True)
        for tool in (
            "git",
            "dirname",
            "mkdir",
            "env",
            "bash",
            "cp",
            "chmod",
            "mv",
            "mktemp",
            "cat",
        ):
            tool_exe = shutil.which(tool) or f"/usr/bin/{tool}"
            os.symlink(tool_exe, os.path.join(tool_bin, tool), target_is_directory=False)
        minimal_path = os.pathsep.join([sc_bin, tool_bin])
        env = {k: v for k, v in self.env.items() if k != "GLASSTETRIS_SKIP_SC"}
        env["PATH"] = minimal_path
        setsid_exe = shutil.which("setsid") or "/usr/bin/setsid"
        bash_exe = shutil.which("bash") or "/usr/bin/bash"
        result = subprocess.run(
            [setsid_exe, "-w", bash_exe, INSTALL_SH],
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


    def test_fresh_install_writes_launcher_entry_and_icon(self):
        result = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertTrue(os.path.isfile(self.icon_path))
        self.assertTrue(os.path.isfile(self.desktop_path))
        with open(self.desktop_path, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), self.expected_desktop_text())
        validate = self.desktop_validate()
        self.assertEqual(validate.returncode, 0, validate.stdout + validate.stderr)

    def test_launcher_entry_rerun_is_byte_identical(self):
        self.run_install()
        first_desktop = self.file_sha256(self.desktop_path)
        first_icon = self.file_sha256(self.icon_path)
        result = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertEqual(self.file_sha256(self.desktop_path), first_desktop)
        self.assertEqual(self.file_sha256(self.icon_path), first_icon)

    def test_overwrites_handmade_launcher_entry(self):
        apps_dir = os.path.dirname(self.desktop_path)
        os.makedirs(apps_dir, exist_ok=True)
        handmade = textwrap.dedent(
            f"""\
            [Desktop Entry]
            Version=1.0
            Type=Application
            Name=Glass Tetris
            Comment=Old comment
            Exec=omarchy-shell tonydeagle.tetris toggle
            Icon={self._home}/.local/share/icons/glass-tetris.svg
            Terminal=false
            Categories=Game;Utility;
            Keywords=old;
            """
        )
        with open(self.desktop_path, "w", encoding="utf-8") as handle:
            handle.write(handmade)
        result = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        with open(self.desktop_path, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), self.expected_desktop_text())
        self.assertNotIn("Utility", open(self.desktop_path, encoding="utf-8").read())

    def test_missing_update_desktop_database_does_not_fail_install(self):
        minimal_bin = os.path.join(self._work, "no-udb-bin")
        os.makedirs(minimal_bin, exist_ok=True)
        for tool in (
            "git",
            "bash",
            "dirname",
            "mkdir",
            "env",
            "cp",
            "chmod",
            "mv",
            "mktemp",
            "cat",
        ):
            exe = shutil.which(tool) or f"/usr/bin/{tool}"
            link = os.path.join(minimal_bin, tool)
            if not os.path.lexists(link):
                os.symlink(exe, link, target_is_directory=False)
        env = {
            **self.env,
            "PATH": f"{self._bin}:{minimal_bin}",
        }
        result = subprocess.run(
            ["bash", INSTALL_SH],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertTrue(os.path.isfile(self.desktop_path))

    def test_missing_icon_warns_and_still_writes_desktop_entry(self):
        asset_in_repo = os.path.join(self.content, "assets", "glass-tetris.svg")
        self.assertTrue(os.path.isfile(asset_in_repo))
        os.remove(asset_in_repo)
        subprocess.check_call(["git", "add", "assets/glass-tetris.svg"], cwd=self.content)
        subprocess.check_call(
            [
                "git",
                "-c",
                "user.name=Test",
                "-c",
                "user.email=t@test",
                "commit",
                "-m",
                "drop icon for launcher test",
            ],
            cwd=self.content,
        )
        subprocess.check_call(["git", "push", "origin", "main"], cwd=self.content)
        result = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        combined = result.stderr + result.stdout
        self.assertIn("Icon not found", combined)
        self.assertFalse(os.path.isfile(self.icon_path))
        with open(self.desktop_path, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), self.expected_desktop_text())

    def test_launcher_entry_failure_warns_and_install_continues(self):
        self.run_install()
        apps_dir = os.path.dirname(self.desktop_path)
        os.chmod(apps_dir, 0o555)
        try:
            result = self.run_install()
        finally:
            os.chmod(apps_dir, 0o755)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        combined = result.stderr + result.stdout
        self.assertIn("skipping launcher entry", combined)
        self.assertIn("Done.", combined)
        with open(self._log, encoding="utf-8") as handle:
            log = handle.read()
        self.assertIn("omarchy plugin enable", log)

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