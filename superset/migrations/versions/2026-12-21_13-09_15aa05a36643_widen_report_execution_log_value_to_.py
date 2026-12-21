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
"""widen report_execution_log value to double

Revision ID: 15aa05a36643
Revises: 9aa4bdb1ec05
Create Date: 2026-12-21 13:09:18.968729

"""

import sqlalchemy as sa
from alembic import op

from superset.migrations.shared.utils import is_mysql

# revision identifiers, used by Alembic.
revision = "15aa05a36643"
down_revision = "9aa4bdb1ec05"


def _alter_value(
    existing_type: sa.types.TypeEngine, new_type: sa.types.TypeEngine
) -> None:
    with op.batch_alter_table("report_execution_log") as batch_op:
        batch_op.alter_column(
            "value",
            existing_type=existing_type,
            type_=new_type,
            existing_nullable=True,
        )


def upgrade() -> None:
    """Widen report_execution_log.value to double on MySQL and MariaDB."""
    if is_mysql():
        _alter_value(sa.Float(), sa.Double())


def downgrade() -> None:
    """Narrow back to float. Lossy: values are rounded to single precision."""
    if is_mysql():
        _alter_value(sa.Double(), sa.Float())
