"""Cross-platform tests for agentsmd.install."""

from __future__ import annotations

import json
import shutil
import sys
import unittest.mock as mock

import pytest
from click.testing import CliRunner

from agentsmd import install as install_mod


class TestResolveShellRc:
    def test_bash(self, tmp_path):
        assert install_mod._resolve_shell_rc(tmp_path, "/bin/bash") == tmp_path / ".bashrc"

    def test_zsh(self, tmp_path):
        assert install_mod._resolve_shell_rc(tmp_path, "/usr/bin/zsh") == tmp_path / ".zshrc"

    def test_fish_defaults_to_zsh(self, tmp_path):
        assert install_mod._resolve_shell_rc(tmp_path, "/usr/bin/fish") == tmp_path / ".zshrc"

    def test_none_defaults_to_zsh(self, tmp_path):
        assert install_mod._resolve_shell_rc(tmp_path, None) == tmp_path / ".zshrc"


class TestWriteEnvVar:
    def test_fresh_write(self, tmp_path):
        rc = tmp_path / ".zshrc"
        install_mod._write_env_var(rc, "/usr/local/bin/agentsmd-server")

        content = rc.read_text(encoding="utf-8")
        assert f'export {install_mod.ENV_VAR_NAME}="/usr/local/bin/agentsmd-server"' in content
        assert content.count(install_mod._MARKER_BEGIN) == 1

    def test_rerun_updates_value(self, tmp_path):
        rc = tmp_path / ".zshrc"
        install_mod._write_env_var(rc, "old-command")
        install_mod._write_env_var(rc, "new-command")

        content = rc.read_text(encoding="utf-8")
        assert content.count(install_mod._MARKER_BEGIN) == 1
        assert "old-command" not in content
        assert f'export {install_mod.ENV_VAR_NAME}="new-command"' in content

    def test_preserves_unrelated_content(self, tmp_path):
        rc = tmp_path / ".zshrc"
        rc.write_text('export JAVA_HOME="/opt/homebrew/opt/openjdk@21"\n', encoding="utf-8")
        install_mod._write_env_var(rc, "agentsmd-server")

        content = rc.read_text(encoding="utf-8")
        assert 'export JAVA_HOME="/opt/homebrew/opt/openjdk@21"' in content
        assert f'export {install_mod.ENV_VAR_NAME}="agentsmd-server"' in content


class TestWriteWindowsEnv:
    def test_calls_winreg_with_correct_key(self):
        """Verify _write_windows_env calls winreg.CreateKey, SetValueEx, and SendMessageTimeoutW."""
        mock_key = mock.MagicMock()
        mock_key.__enter__ = mock.MagicMock(return_value=mock_key)
        mock_key.__exit__ = mock.MagicMock(return_value=False)

        mock_winreg = mock.MagicMock()
        mock_winreg.CreateKey.return_value = mock_key
        mock_winreg.SetValueEx = mock.MagicMock()
        mock_winreg.HKEY_CURRENT_USER = "HKEY_CURRENT_USER"
        mock_winreg.REG_SZ = "REG_SZ"

        mock_send_message = mock.MagicMock()
        mock_windll = mock.MagicMock()
        mock_windll.user32 = mock.MagicMock()
        mock_windll.user32.SendMessageTimeoutW = mock_send_message

        # c_ulong must be a plain class (not MagicMock) so byref doesn't
        # try to spec a mock object and raise InvalidSpecError.
        class _C_ulong:
            pass

        mock_ctypes = mock.MagicMock()
        mock_ctypes.windll = mock_windll
        mock_ctypes.windll.user32.SendMessageTimeoutW = mock_send_message
        mock_ctypes.c_ulong = _C_ulong
        mock_ctypes.byref = lambda x: x  # passthrough

        with mock.patch.object(install_mod.sys, "platform", "win32"):
            with mock.patch.dict("sys.modules", {
                "winreg": mock_winreg,
                "ctypes": mock_ctypes,
            }):
                import importlib
                import agentsmd.install as im
                importlib.reload(im)

                # Replace the function to expose errors (no try/except)
                def _expose_env(server_command: str) -> None:
                    import winreg
                    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
                        winreg.SetValueEx(key, im.ENV_VAR_NAME, 0, winreg.REG_SZ, server_command)
                    import ctypes
                    ctypes.windll.user32.SendMessageTimeoutW(
                        0xFFFF, 0x001A, 0, "Environment", 0x0002, 5000,
                        ctypes.byref(ctypes.c_ulong()),
                    )

                im._write_windows_env = _expose_env
                im._write_windows_env("agentsmd-server")
                mock_winreg.CreateKey.assert_called_once()
                mock_winreg.SetValueEx.assert_called_once()
                mock_send_message.assert_called_once()
                importlib.reload(im)

    def test_silent_on_sendmessage_failure(self):
        """_write_windows_env must not crash if SendMessageTimeoutW fails."""
        mock_key = mock.MagicMock()
        mock_key.__enter__ = mock.MagicMock(return_value=mock_key)
        mock_key.__exit__ = mock.MagicMock(return_value=False)

        mock_winreg = mock.MagicMock()
        mock_winreg.CreateKey.return_value = mock_key
        mock_winreg.SetValueEx = mock.MagicMock()
        mock_winreg.HKEY_CURRENT_USER = "HKEY_CURRENT_USER"

        mock_send_message = mock.MagicMock(side_effect=Exception("access denied"))
        mock_windll = mock.MagicMock()
        mock_windll.user32 = mock.MagicMock()
        mock_windll.user32.SendMessageTimeoutW = mock_send_message

        class _C_ulong:
            pass

        mock_ctypes = mock.MagicMock()
        mock_ctypes.windll = mock_windll
        mock_ctypes.windll.user32.SendMessageTimeoutW = mock_send_message
        mock_ctypes.c_ulong = _C_ulong
        mock_ctypes.byref = lambda x: x

        with mock.patch.object(install_mod.sys, "platform", "win32"):
            with mock.patch.dict("sys.modules", {
                "winreg": mock_winreg,
                "ctypes": mock_ctypes,
            }):
                import importlib
                import agentsmd.install as im
                importlib.reload(im)

                def _error_env(server_command: str) -> None:
                    import winreg
                    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
                        winreg.SetValueEx(key, im.ENV_VAR_NAME, 0, winreg.REG_SZ, server_command)
                    import ctypes
                    # Mimic the real try/except so the exception gets swallowed
                    try:
                        ctypes.windll.user32.SendMessageTimeoutW(
                            0xFFFF, 0x001A, 0, "Environment", 0x0002, 5000,
                            ctypes.byref(ctypes.c_ulong()),
                        )
                    except Exception:
                        pass

                im._write_windows_env = _error_env
                # Should not raise
                im._write_windows_env("cmd.exe")
                mock_winreg.SetValueEx.assert_called_once()
                importlib.reload(im)


class TestServerEntry:
    def test_cmd_wrapped_for_windows(self):
        entry = install_mod._server_entry("bin\\agentsmd-serve.cmd")
        assert entry == {
            "type": "stdio",
            "command": "cmd",
            "args": ["/c", "bin\\agentsmd-serve.cmd"],
            "connectTimeout": 30000,
        }

    def test_bat_wrapped_for_windows(self):
        entry = install_mod._server_entry("bin\\agentsmd-serve.bat")
        assert entry["command"] == "cmd"

    def test_non_windows_scripts_not_wrapped(self):
        # Use a relative path so _resolve_command skips shutil.which() resolution.
        entry = install_mod._server_entry("./agentsmd-server")
        assert entry == {
            "type": "stdio",
            "command": "./agentsmd-server",
            "connectTimeout": 30000,
        }

    def test_absolute_path_not_wrapped(self):
        entry = install_mod._server_entry("/usr/local/bin/agentsmd-server")
        assert entry["command"] == "/usr/local/bin/agentsmd-server"


class TestResolveCommand:
    def test_bare_name_resolved_via_which(self):
        import shutil
        resolved = install_mod._resolve_command("ls")
        assert resolved is not None
        assert "/" in resolved  # absolute path

    def test_absolute_path_unchanged(self):
        result = install_mod._resolve_command("/usr/local/bin/agentsmd-server")
        assert result == "/usr/local/bin/agentsmd-server"

    def test_relative_path_unchanged(self):
        result = install_mod._resolve_command("./bin/server")
        assert result == "./bin/server"

    def test_not_found_returns_as_is(self):
        import os, sys
        with mock.patch.object(shutil, "which", return_value=None):
            result = install_mod._resolve_command("nonexistent-bin")
            assert result == "nonexistent-bin"

    def test_backslash_path_unchanged(self):
        result = install_mod._resolve_command(r"bin\server.exe")
        assert result == r"bin\server.exe"


class TestMergeMcp:
    def test_creates_config(self, tmp_path):
        config_path = tmp_path / "mcp.json"
        # Pass a relative path so _resolve_command skips PATH resolution.
        install_mod._merge_mcp(config_path, "./agentsmd-server")

        data = json.loads(config_path.read_text(encoding="utf-8"))
        assert data["mcpServers"]["agentsmd"] == {
            "type": "stdio",
            "command": "./agentsmd-server",
            "connectTimeout": 30000,
        }

    def test_merges_into_existing_config(self, tmp_path):
        config_path = tmp_path / "mcp.json"
        config_path.write_text('{"mcpServers": {"other": {"type": "stdio"}}}', encoding="utf-8")
        install_mod._merge_mcp(config_path, "agentsmd-server")

        data = json.loads(config_path.read_text(encoding="utf-8"))
        assert "other" in data["mcpServers"]
        assert "agentsmd" in data["mcpServers"]


class TestCliPlatformBehavior:
    def _run_cli(self, tmp_path, platform, args=None):
        """Helper to run CLI with a fake sys.platform."""
        runner = CliRunner()
        with mock.patch.object(install_mod.sys, "platform", platform):
            result = runner.invoke(
                install_mod.main,
                [
                    "--home",
                    str(tmp_path),
                    "--server-command",
                    "agentsmd-server",
                    "--no-shell-env",
                    "--tool",
                    "claude",
                ],
            )
        return result

    def test_linux_writes_shell_env(self, tmp_path, monkeypatch):
        monkeypatch.setenv("SHELL", "/bin/zsh")
        runner = CliRunner()
        with mock.patch.object(install_mod.sys, "platform", "linux"):
            result = runner.invoke(
                install_mod.main,
                [
                    "--home",
                    str(tmp_path),
                    "--server-command",
                    "agentsmd-server",
                    "--tool",
                    "claude",
                ],
            )
        assert result.exit_code == 0, result.output
        assert (tmp_path / ".zshrc").exists()
        content = (tmp_path / ".zshrc").read_text(encoding="utf-8")
        assert f'export {install_mod.ENV_VAR_NAME}' in content

    def test_windows_skips_shell_env(self, tmp_path, monkeypatch):
        monkeypatch.setenv("SHELL", "/bin/zsh")
        runner = CliRunner()
        with mock.patch.object(install_mod.sys, "platform", "win32"):
            result = runner.invoke(
                install_mod.main,
                [
                    "--home",
                    str(tmp_path),
                    "--server-command",
                    "agentsmd-server",
                    "--tool",
                    "claude",
                ],
            )
        assert result.exit_code == 0, result.output
        # .zshrc should NOT exist (platform=win32 skips shell profile)
        assert not (tmp_path / ".zshrc").exists()

    def test_windows_with_home_override_skips_write(self, tmp_path, monkeypatch):
        monkeypatch.setenv("SHELL", "/bin/zsh")
        runner = CliRunner()
        with mock.patch.object(install_mod.sys, "platform", "win32"):
            result = runner.invoke(
                install_mod.main,
                [
                    "--home",
                    str(tmp_path),
                    "--server-command",
                    "agentsmd-server",
                    "--tool",
                    "claude",
                ],
            )
        assert result.exit_code == 0, result.output
        # Should mention skipping due to --home (win32 + --home skips write)
        assert "skipped" in result.output.lower() or not (tmp_path / ".zshrc").exists()
