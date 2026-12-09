from __future__ import annotations

from datetime import timedelta
from uuid import uuid4

import pandas as pd
from pytest_mock import MockerFixture
from sqlalchemy.orm import Session

from superset.commands.report.alert import AlertCommand
from superset.commands.report.log_prune import AsyncPruneReportScheduleLogCommand
from superset.daos.report import ReportScheduleDAO
from superset.reports.models import (
    ReportExecutionLog,
    ReportSchedule,
    ReportScheduleType,
    ReportScheduleValidatorType,
    ReportState,
)
from superset.utils import json
from superset.utils.dates import naive_utcnow

RETENTION_DAYS = 30


def _make_schedule(
    session: Session,
    schedule_type: ReportScheduleType,
    config: dict[str, object] | None = None,
) -> ReportSchedule:
    report = ReportSchedule(
        name="prune-test",
        type=schedule_type,
        crontab="* * * * *",
        log_retention=RETENTION_DAYS,
        validator_config_json=json.dumps(config) if config is not None else None,
    )
    session.add(report)
    session.flush()
    return report


def _add_old_logs(session: Session, report: ReportSchedule, count: int) -> None:
    """Add `count` logs older than retention. The log's value is its age in days,
    so a smaller value means a newer row."""
    for i in range(count):
        age_days = RETENTION_DAYS + 10 + i
        when = naive_utcnow() - timedelta(days=age_days)
        session.add(
            ReportExecutionLog(
                report_schedule=report,
                scheduled_dttm=when,
                end_dttm=when,
                state=ReportState.SUCCESS,
                value=float(age_days),
            )
        )
    session.flush()


def _remaining_values(session: Session, report: ReportSchedule) -> list[float]:
    session.expire_all()
    logs = (
        session.query(ReportExecutionLog)
        .filter(ReportExecutionLog.report_schedule_id == report.id)
        .order_by(ReportExecutionLog.end_dttm.desc())
        .all()
    )
    return [log.value for log in logs]


def test_prune_keeps_newest_rows_for_consecutive_alert(session: Session) -> None:
    report = _make_schedule(
        session,
        ReportScheduleType.ALERT,
        {"op": ">", "threshold": 10, "consecutive_checks": 3},
    )
    _add_old_logs(session, report, count=5)

    AsyncPruneReportScheduleLogCommand().run()

    # the 3 newest rows survive even though all are past retention
    assert _remaining_values(session, report) == [40.0, 41.0, 42.0]
    # and the alert can still read the history it needs
    recent = ReportScheduleDAO.find_recent_alert_results(report, limit=3)
    assert [log.value for log in recent] == [40.0, 41.0, 42.0]


def test_prune_keeps_previous_row_for_percent_change_single_check(
    session: Session,
) -> None:
    report = _make_schedule(
        session,
        ReportScheduleType.ALERT,
        {
            "op": ">",
            "threshold": 10,
            "mode": "percent_change",
            "direction": "increase",
            "consecutive_checks": 1,
        },
    )
    _add_old_logs(session, report, count=4)

    AsyncPruneReportScheduleLogCommand().run()

    assert _remaining_values(session, report) == [40.0]


def test_prune_deletes_all_old_rows_for_plain_alert(session: Session) -> None:
    report = _make_schedule(
        session,
        ReportScheduleType.ALERT,
        {"op": ">", "threshold": 10},
    )
    _add_old_logs(session, report, count=4)

    AsyncPruneReportScheduleLogCommand().run()

    assert _remaining_values(session, report) == []


def test_prune_deletes_all_old_rows_for_report(session: Session) -> None:
    report = _make_schedule(session, ReportScheduleType.REPORT)
    _add_old_logs(session, report, count=4)

    AsyncPruneReportScheduleLogCommand().run()

    assert _remaining_values(session, report) == []