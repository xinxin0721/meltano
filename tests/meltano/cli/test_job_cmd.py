from __future__ import annotations

import json
import typing as t
from unittest import mock

import pytest

from asserts import assert_cli_runner
from meltano.cli import cli

if t.TYPE_CHECKING:
    from tests.fixtures.cli import MeltanoCliRunner


class TestCliJob:
    @pytest.mark.usefixtures("session", "project")
    def test_job_add(self, cli_runner, task_sets_service) -> None:
        # singular task with job
        with (
            mock.patch(
                "meltano.cli.job.TaskSetsService",
                return_value=task_sets_service,
            ),
            mock.patch("meltano.cli.job._validate_tasks", return_value=True),
        ):
            res = cli_runner.invoke(
                cli,
                [
                    "job",
                    "add",
                    "job-mock",
                    "--tasks",
                    "'tap-mock target-mock'",
                ],
            )
            assert_cli_runner(res)
            task_sets = task_sets_service.get("job-mock")

            assert task_sets.name == "job-mock"
            assert task_sets.tasks == ["tap-mock target-mock"]

            # valid pseudo-list of tasks
            res = cli_runner.invoke(
                cli,
                [
                    "job",
                    "add",
                    "job-mock2",
                    "--tasks",
                    "['tap-mock target-mock', 'tap-mock2 target-mock2']",
                ],
            )
            assert_cli_runner(res)

            task_sets = task_sets_service.get("job-mock2")
            assert task_sets.name == "job-mock2"
            assert task_sets.tasks == ["tap-mock target-mock", "tap-mock2 target-mock2"]

            # verify that you can't add a job with the same name
            res = cli_runner.invoke(
                cli,
                [
                    "job",
                    "add",
                    "job-mock2",
                    "--tasks",
                    "['tap-mock target-mock', 'tap-mock2 target-mock2']",
                ],
            )
            assert res.exit_code == 1
            assert "Job 'job-mock2' already exists" in str(res.exception)

            # invalid task - schema validation fails
            res = cli_runner.invoke(
                cli,
                [
                    "job",
                    "add",
                    "job-mock-bad-schema",
                    "--tasks",
                    '["tap-gitlab target-jsonl", "dbt:run", 5]',
                ],
                catch_exceptions=True,
            )
            assert res.exit_code == 1
            assert "Failed to validate task schema" in str(res.exception)

            # invalid task - yaml parsing failure
            res = cli_runner.invoke(
                cli,
                [
                    "job",
                    "add",
                    "job-mock-bad-yaml",
                    "--tasks",
                    "['tap-mock target-mock'",
                ],
                catch_exceptions=True,
            )
            assert res.exit_code == 1
            assert "Failed to parse yaml" in str(res.exception)

    @pytest.mark.usefixtures("session", "tap", "target")
    def test_job_add_invalid(self, cli_runner: MeltanoCliRunner) -> None:
        """Add a job with an invalid EL block should raise an error."""
        res = cli_runner.invoke(
            cli,
            [
                "job",
                "add",
                "job-mock-bad-el",
                "--tasks",
                '["target-mock tap-mock"]',
            ],
            catch_exceptions=True,
        )
        assert res.exit_code == 1
        assert "Job 'job-mock-bad-el' has invalid task" in str(res.exception)

    @pytest.mark.usefixtures("session", "project")
    def test_job_set(self, cli_runner, task_sets_service) -> None:
        # singular task with job
        with (
            mock.patch(
                "meltano.cli.job.TaskSetsService",
                return_value=task_sets_service,
            ),
            mock.patch("meltano.cli.job._validate_tasks", return_value=True),
        ):
            res = cli_runner.invoke(
                cli,
                [
                    "job",
                    "add",
                    "job-set-mock",
                    "--tasks",
                    "'tap-mock target-mock'",
                ],
            )
            assert_cli_runner(res)
            assert task_sets_service.exists("job-set-mock")

            res = cli_runner.invoke(
                cli,
                [
                    "job",
                    "set",
                    "job-set-mock",
                    "--tasks",
                    "'tap2-mock target2-mock'",
                ],
            )

            task_sets = task_sets_service.get("job-set-mock")
            assert task_sets.name == "job-set-mock"
            assert task_sets.tasks == ["tap2-mock target2-mock"]

    @pytest.mark.order(after="test_job_add")
    @pytest.mark.usefixtures("session", "project")
    def test_job_remove(self, cli_runner, task_sets_service) -> None:
        # singular task with job
        with (
            mock.patch(
                "meltano.cli.job.TaskSetsService",
                return_value=task_sets_service,
            ),
            mock.patch("meltano.cli.job._validate_tasks", return_value=True),
        ):
            res = cli_runner.invoke(
                cli,
                [
                    "job",
                    "add",
                    "job-remove-mock",
                    "--tasks",
                    "'tap-mock target-mock'",
                ],
            )
            assert_cli_runner(res)
            assert task_sets_service.exists("job-mock")

            res = cli_runner.invoke(cli, ["job", "remove", "job-remove-mock"])
            assert_cli_runner(res)
            assert not task_sets_service.exists("job-remove-mock")

    @pytest.mark.usefixtures("session", "project")
    def test_job_list(self, cli_runner, task_sets_service) -> None:
        # singular task with job
        with (
            mock.patch(
                "meltano.cli.job.TaskSetsService",
                return_value=task_sets_service,
            ),
            mock.patch("meltano.cli.job._validate_tasks", return_value=True),
        ):
            cli_args = [
                "job",
                "add",
                "job-list-mock",
                "--tasks",
                "'tap-mock target-mock'",
            ]
            res = cli_runner.invoke(cli, cli_args)
            assert_cli_runner(res)
            assert task_sets_service.exists("job-list-mock")

            cli_args = [
                "job",
                "add",
                "job-list-mock2",
                "--tasks",
                "'tap-mock2 target-mock2'",
            ]
            res = cli_runner.invoke(cli, cli_args)
            assert_cli_runner(res)
            assert task_sets_service.exists("job-list-mock2")

            # test vanilla
            res = cli_runner.invoke(cli, ["job", "list"])
            assert_cli_runner(res)
            assert "job-list-mock: ['tap-mock target-mock']" in res.output
            assert "job-list-mock2: ['tap-mock2 target-mock2']" in res.output

            # test singular json list
            res = cli_runner.invoke(
                cli,
                ["job", "list", "--format=json", "job-list-mock"],
            )
            assert_cli_runner(res)
            output = json.loads(res.stdout)
            assert output["job_name"] == "job-list-mock"
            assert output["tasks"] == ["tap-mock target-mock"]

    @pytest.mark.usefixtures("session", "project")
    def test_job_list_json_all(self, cli_runner, task_sets_service) -> None:
        """List all jobs as JSON (no job name) returns {"jobs": [...]}."""
        with (
            mock.patch(
                "meltano.cli.job.TaskSetsService",
                return_value=task_sets_service,
            ),
            mock.patch("meltano.cli.job._validate_tasks", return_value=True),
        ):
            # 创建两个 job
            res = cli_runner.invoke(
                cli,
                [
                    "job",
                    "add",
                    "job-json-all-1",
                    "--tasks",
                    "'tap-mock target-mock'",
                ],
            )
            assert_cli_runner(res)

            res = cli_runner.invoke(
                cli,
                [
                    "job",
                    "add",
                    "job-json-all-2",
                    "--tasks",
                    "'tap-mock2 target-mock2'",
                ],
            )
            assert_cli_runner(res)

            # 不带 job 名称调用 job list --format=json
            res = cli_runner.invoke(cli, ["job", "list", "--format=json"])
            assert_cli_runner(res)

            output = json.loads(res.stdout)

            # 顶层结构必须是 {"jobs": [...]}
            assert "jobs" in output
            assert isinstance(output["jobs"], list)
            assert len(output["jobs"]) >= 2

            # 每个 job 都必须包含 job_name 和 tasks 字段
            for job in output["jobs"]:
                assert "job_name" in job
                assert "tasks" in job

            # 两个新建的 job 都必须出现在列表中
            job_names = [j["job_name"] for j in output["jobs"]]
            assert "job-json-all-1" in job_names
            assert "job-json-all-2" in job_names

            job1 = next(j for j in output["jobs"] if j["job_name"] == "job-json-all-1")
            assert job1["tasks"] == ["tap-mock target-mock"]

            job2 = next(j for j in output["jobs"] if j["job_name"] == "job-json-all-2")
            assert job2["tasks"] == ["tap-mock2 target-mock2"]

    @pytest.mark.usefixtures("session", "project")
    def test_job_list_nonexistent_job(self, cli_runner, task_sets_service) -> None:
        """Listing a nonexistent job prints a yellow warning, no JSON."""
        with mock.patch(
            "meltano.cli.job.TaskSetsService",
            return_value=task_sets_service,
        ):
            res = cli_runner.invoke(
                cli,
                ["job", "list", "nonexistent-job"],
            )
            assert_cli_runner(res)

            # 必须输出 "Job '...' does not exist." 提示信息
            assert "Job 'nonexistent-job' does not exist." in res.output

            # 输出中不能包含任何 JSON 结构字符
            assert "{" not in res.output
            assert "}" not in res.output
