# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

from datetime import UTC, datetime
from enum import StrEnum
from typing import ClassVar

from sqlmodel import Field, SQLModel


def _utc_now() -> datetime:
    return datetime.now(UTC)


class VaultTokenStatus(StrEnum):
    ACTIVE = "active"
    CONSUMED = "consumed"


class PaymentIntentStatus(StrEnum):
    PENDING = "pending"
    COMPLETED = "completed"


class VaultToken(SQLModel, table=True):
    __tablename__: ClassVar[str] = "vault_token"  # type: ignore[assignment]

    id: str = Field(primary_key=True)
    idempotency_key: str = Field(unique=True, index=True)
    payment_method_json: str
    allowance_json: str
    billing_address_json: str | None = Field(default=None)
    risk_signals_json: str = Field(default="[]")
    status: VaultTokenStatus = Field(default=VaultTokenStatus.ACTIVE)
    metadata_json: str = Field(default="{}")
    created_at: datetime = Field(default_factory=_utc_now)


class PaymentIntent(SQLModel, table=True):
    __tablename__: ClassVar[str] = "payment_intent"  # type: ignore[assignment]

    id: str = Field(primary_key=True)
    vault_token_id: str = Field(foreign_key="vault_token.id", index=True)
    amount: int
    currency: str
    status: PaymentIntentStatus = Field(default=PaymentIntentStatus.PENDING)
    created_at: datetime = Field(default_factory=_utc_now)
    completed_at: datetime | None = Field(default=None)


class IdempotencyRecord(SQLModel, table=True):
    __tablename__: ClassVar[str] = "idempotency_store"  # type: ignore[assignment]

    idempotency_key: str = Field(primary_key=True)
    request_hash: str = Field(index=True)
    response_status: int
    response_body_json: str
    created_at: datetime = Field(default_factory=_utc_now)
