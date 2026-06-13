from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from meltano.core.logging.job_logging_service import JobLoggingService


@pytest.fixture
def service() -> JobLoggingService:
    """Create a JobLoggingService with a mock project."""
    return JobLoggingService(project=MagicMock())


class TestTailFile:
    """Tests for JobLoggingService.tail_file."""

    def test_fewer_lines_than_requested(self, service, tmp_path):
        """When the file has fewer lines than requested, return all lines."""
        log = tmp_path / "short.log"
        log.write_text("line1\nline2\nline3\n")

        result = service.tail_file(log, lines=10)

        assert result == ["line1", "line2", "line3"]

    def test_trailing_newline_excluded(self, service, tmp_path):
        """A file ending with a newline should not produce a trailing empty string."""
        log = tmp_path / "trailing.log"
        log.write_text("alpha\nbeta\n")

        result = service.tail_file(log, lines=5)

        assert result == ["alpha", "beta"]
        assert result[-1] != ""

    def test_invalid_utf8_replaced(self, service, tmp_path):
        """Invalid UTF-8 bytes are decoded with the replacement character."""
        log = tmp_path / "binary.log"
        log.write_bytes(b"good line\nbad \xff byte\n")

        result = service.tail_file(log, lines=5)

        assert result[0] == "good line"
        assert "\ufffd" in result[1]


class TestReadJobLog:
    """Tests for JobLoggingService.read_job_log."""

    def test_fewer_lines_than_requested(self, service, tmp_path):
        log = tmp_path / "job.log"
        log.write_text("a\nb\nc\n")
        job = MagicMock()

        with patch.object(service, "get_job_log_path", return_value=log):
            content, exists = service.read_job_log(job, tail_lines=10)

        assert exists is True
        assert content == "a\nb\nc"

    def test_trailing_newline_excluded(self, service, tmp_path):
        log = tmp_path / "job.log"
        log.write_text("x\ny\n")
        job = MagicMock()

        with patch.object(service, "get_job_log_path", return_value=log):
            content, exists = service.read_job_log(job, tail_lines=5)

        assert not content.endswith("\n")
        assert content == "x\ny"

    def test_invalid_utf8_replaced(self, service, tmp_path):
        log = tmp_path / "job.log"
        log.write_bytes(b"ok\nbad \xfe\xff val\n")
        job = MagicMock()

        with patch.object(service, "get_job_log_path", return_value=log):
            content, exists = service.read_job_log(job, tail_lines=5)

        assert exists is True
        assert "\ufffd" in content
