"""Tests for JobLoggingService.tail_file and read_job_log."""

from __future__ import annotations

import typing as t
from unittest.mock import MagicMock, patch

import pytest

from meltano.core.logging.job_logging_service import JobLoggingService

if t.TYPE_CHECKING:
    from pathlib import Path


@pytest.fixture
def service(tmp_path: Path) -> JobLoggingService:
    project = MagicMock()
    project.dirs.job_logs = MagicMock(return_value=tmp_path)
    return JobLoggingService(project)


class TestTailFile:
    def test_file_shorter_than_requested(
        self,
        service: JobLoggingService,
        tmp_path: Path,
    ) -> None:
        """When the file has fewer lines than requested, all lines are returned."""
        log = tmp_path / "short.log"
        log.write_text("alpha\nbeta\ngamma\n", encoding="utf-8")

        result = service.tail_file(log, lines=100)

        assert result == ["alpha", "beta", "gamma"]

    def test_trailing_newline_produces_no_empty_entry(
        self,
        service: JobLoggingService,
        tmp_path: Path,
    ) -> None:
        """A file ending with a newline must not yield a trailing empty string."""
        log = tmp_path / "trailing.log"
        log.write_text("one\ntwo\nthree\n", encoding="utf-8")

        result = service.tail_file(log, lines=10)

        assert "" not in result
        assert result == ["one", "two", "three"]

    def test_invalid_utf8_uses_replacement(
        self,
        service: JobLoggingService,
        tmp_path: Path,
    ) -> None:
        """Non-UTF-8 bytes are decoded with the replacement character."""
        log = tmp_path / "bad_utf8.log"
        log.write_bytes(b"good line\n\xff\xfe broken\nlast\n")

        result = service.tail_file(log, lines=10)

        assert len(result) == 3
        assert result[0] == "good line"
        assert "\ufffd" in result[1]  # U+FFFD replacement character
        assert result[2] == "last"


class TestReadJobLog:
    @staticmethod
    def _make_job() -> MagicMock:
        job = MagicMock()
        job.job_name = "test_state"
        job.run_id = "abc-123"
        return job

    def test_file_shorter_than_requested(
        self,
        service: JobLoggingService,
        tmp_path: Path,
    ) -> None:
        """read_job_log with tail returns all lines when file is shorter."""
        log = tmp_path / "elt.log"
        log.write_text("alpha\nbeta\ngamma\n", encoding="utf-8")
        job = self._make_job()

        with patch.object(service, "get_job_log_path", return_value=log):
            content, exists = service.read_job_log(job, tail_lines=100)

        assert exists is True
        assert content == "alpha\nbeta\ngamma"

    def test_trailing_newline_produces_no_empty_entry(
        self,
        service: JobLoggingService,
        tmp_path: Path,
    ) -> None:
        """read_job_log tail result must not contain a trailing empty line."""
        log = tmp_path / "elt.log"
        log.write_text("one\ntwo\nthree\n", encoding="utf-8")
        job = self._make_job()

        with patch.object(service, "get_job_log_path", return_value=log):
            content, exists = service.read_job_log(job, tail_lines=10)

        assert exists is True
        lines = content.split("\n")
        assert "" not in lines
        assert lines == ["one", "two", "three"]

    def test_invalid_utf8_uses_replacement(
        self,
        service: JobLoggingService,
        tmp_path: Path,
    ) -> None:
        """read_job_log decodes invalid UTF-8 with replacement characters."""
        log = tmp_path / "elt.log"
        log.write_bytes(b"good line\n\xff\xfe broken\nlast\n")
        job = self._make_job()

        with patch.object(service, "get_job_log_path", return_value=log):
            content, exists = service.read_job_log(job, tail_lines=10)

        assert exists is True
        assert "good line" in content
        assert "\ufffd" in content
        assert content.endswith("last")

    def test_log_not_exists(
        self,
        service: JobLoggingService,
        tmp_path: Path,
    ) -> None:
        """read_job_log returns ('', False) when the log file is missing."""
        missing = tmp_path / "nonexistent" / "elt.log"
        job = self._make_job()

        with patch.object(service, "get_job_log_path", return_value=missing):
            content, exists = service.read_job_log(job, tail_lines=5)

        assert exists is False
        assert content == ""
