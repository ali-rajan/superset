# Licensed to the Apache Software Foundation (ASF) under one
# or more contributor license agreements.  See the NOTICE file
# distributed with this work for additional information
# regarding copyright ownership.  The ASF licenses this file
# to you under the Apache License, Version 2.0 (the
# "License"); you may not use this file except in compliance
# with the License.  You may obtain a copy of the License at
#
#   http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing,
# software distributed under the License is distributed on an
# "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
# KIND, either express or implied.  See the License for the
# specific language governing permissions and limitations
# under the License.
"""Tests for migration ``15aa05a36643_widen_report_execution_log_value``."""

from __future__ import annotations

import io
from importlib import import_module
from typing import Callable

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from pytest_mock import MockerFixture

migration = import_module(
    "superset.migrations.versions."
    "2026-12-21_13-09_15aa05a36643_widen_report_execution_log_value_to_"
)


def _render(
    mocker: MockerFixture,
    dialect_name: str,
    step: Callable[[], None],
    mysql: bool = True,
) -> list[str]:
    """Run ``step`` in offline mode and return the ALTER statements it emits."""
    buffer = io.StringIO()
    context = MigrationContext.configure(
        dialect_name=dialect_name,
        opts={"as_sql": True, "output_buffer": buffer},
    )
    mocker.patch.object(migration, "op", Operations(context))
    mocker.patch.object(migration, "is_mysql", return_value=mysql)
    step()
    return [
        line.strip().replace("`", "")
        for line in buffer.getvalue().splitlines()
        if line.strip().startswith("ALTER TABLE")
    ]


@pytest.mark.parametrize("dialect_name", ["mysql", "mariadb"])
@pytest.mark.parametrize(
    "step,column_type",
    [(migration.upgrade, "DOUBLE"), (migration.downgrade, "FLOAT")],
)
def test_alters_value_type(
    mocker: MockerFixture,
    dialect_name: str,
    step: Callable[[], None],
    column_type: str,
) -> None:
    statements = _render(mocker, dialect_name, step)

    assert len(statements) == 1
    assert statements[0].startswith(
        f"ALTER TABLE report_execution_log MODIFY value {column_type}"
    )


@pytest.mark.parametrize("step", [migration.upgrade, migration.downgrade])
def test_skips_other_databases(mocker: MockerFixture, step: Callable[[], None]) -> None:
    assert _render(mocker, "postgresql", step, mysql=False) == []
