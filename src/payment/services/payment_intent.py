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

import uuid
from datetime import UTC, datetime

from sqlmodel import Session

from src.payment.api.schemas import (
    CreatePaymentIntentRequest,
    PaymentIntentResponse,
    PaymentIntentStatusEnum,
)
from src.payment.db.models import PaymentIntent, PaymentIntentStatus, VaultTokenStatus
from src.payment.services.vault_token import (
    get_allowance,
    get_vault_token,
    is_token_expired,
)


class VaultTokenNotFoundError(Exception):
    def __init__(self, token_id: str):
        self.token_id = token_id
        super().__init__(f"Vault token '{token_id}' not found")


class VaultTokenConsumedError(Exception):
    def __init__(self, token_id: str):
        self.token_id = token_id
        super().__init__(f"Vault token '{token_id}' has already been consumed")


class VaultTokenExpiredError(Exception):
    def __init__(self, token_id: str):
        self.token_id = token_id
        super().__init__(f"Vault token '{token_id}' has expired")


class AmountExceedsAllowanceError(Exception):
    def __init__(self, amount: int, max_amount: int):
        self.amount = amount
        self.max_amount = max_amount
        super().__init__(
            f"Payment amount {amount} exceeds maximum allowance of {max_amount}"
        )


class CurrencyMismatchError(Exception):
    def __init__(self, requested: str, allowed: str):
        self.requested = requested
        self.allowed = allowed
        super().__init__(
            f"Currency '{requested}' does not match allowance currency '{allowed}'"
        )


def generate_payment_intent_id() -> str:
    return f"pi_{uuid.uuid4().hex[:12]}"


def create_and_process_payment_intent(
    db: Session,
    request: CreatePaymentIntentRequest,
) -> PaymentIntentResponse:
    vault_token = get_vault_token(db, request.vault_token)

    if vault_token is None:
        raise VaultTokenNotFoundError(request.vault_token)

    if vault_token.status == VaultTokenStatus.CONSUMED:
        raise VaultTokenConsumedError(request.vault_token)

    if is_token_expired(vault_token):
        raise VaultTokenExpiredError(request.vault_token)

    allowance = get_allowance(vault_token)

    max_amount: int = allowance.get("max_amount", 0)
    if request.amount > max_amount:
        raise AmountExceedsAllowanceError(request.amount, max_amount)

    allowed_currency: str = str(allowance.get("currency", "")).lower()
    if request.currency.lower() != allowed_currency:
        raise CurrencyMismatchError(request.currency.lower(), allowed_currency)

    payment_intent_id = generate_payment_intent_id()
    now = datetime.now(UTC)

    payment_intent = PaymentIntent(
        id=payment_intent_id,
        vault_token_id=vault_token.id,
        amount=request.amount,
        currency=request.currency.lower(),
        status=PaymentIntentStatus.COMPLETED,
        created_at=now,
        completed_at=now,
    )

    vault_token.status = VaultTokenStatus.CONSUMED

    db.add(payment_intent)
    db.commit()
    db.refresh(payment_intent)

    return PaymentIntentResponse(
        id=payment_intent.id,
        vault_token_id=payment_intent.vault_token_id,
        amount=payment_intent.amount,
        currency=payment_intent.currency,
        status=PaymentIntentStatusEnum.COMPLETED,
        created_at=payment_intent.created_at,
        completed_at=payment_intent.completed_at,
    )
