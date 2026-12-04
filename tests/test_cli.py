"""Tests for CLI argument parsing and commands."""

from __future__ import annotations

import tempfile
from unittest.mock import patch

from log_source_monitor.cli import main


class TestCLIParsing:
    def test_no_args_shows_help(self, capsys):
        with patch("sys.argv", ["log-monitor"]):
            main()
        captured = capsys.readouterr()
        assert "usage" in captured.out.lower() or "log-monitor" in captured.out

    def test_collect_mock(self, capsys):
        with tempfile.NamedTemporaryFile(suffix=".db") as f:
            with patch("sys.argv", ["log-monitor", "--db", f.name, "collect", "--mock"]):
                main()
            captured = capsys.readouterr()
            assert "Mock collection" in captured.out

    def test_status_empty(self, capsys):
        with tempfile.NamedTemporaryFile(suffix=".db") as f:
            with patch("sys.argv", ["log-monitor", "--db", f.name, "status"]):
                main()
            captured = capsys.readouterr()
            assert "No sources" in captured.out

    def test_collect_then_status(self, capsys):
        with tempfile.NamedTemporaryFile(suffix=".db") as f:
            with patch("sys.argv", ["log-monitor", "--db", f.name, "collect", "--mock"]):
                main()
            with patch("sys.argv", ["log-monitor", "--db", f.name, "status"]):
                main()
            captured = capsys.readouterr()
            assert "windows-security" in captured.out

    def test_collect_then_analyze(self, capsys):
        with tempfile.NamedTemporaryFile(suffix=".db") as f:
            with patch("sys.argv", ["log-monitor", "--db", f.name, "collect", "--mock"]):
                main()
            with patch("sys.argv", ["log-monitor", "--db", f.name, "analyze"]):
                main()
            captured = capsys.readouterr()
            assert "Summary" in captured.out
