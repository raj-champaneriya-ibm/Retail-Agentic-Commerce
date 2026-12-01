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

import json
import uuid
from datetime import datetime
from typing import Any

from sqlmodel import Session, select

from src.merchant.db.models import CheckoutSession
from src.payment.api.schemas import (
    DelegatePaymentRequest,
    DelegatePaymentResponse,
    VaultTokenMetadata,
)
from src.payment.db.models import VaultToken


class CheckoutSessionNotFoundError(Exception):
    def __init__(self, session_id: str):
        self.session_id = session_id
        super().__init__(f"Checkout session '{session_id}' not found")


def generate_vault_token_id() -> str:
    return f"vt_{uuid.uuid4().hex[:12]}"


def validate_checkout_session(db: Session, checkout_session_id: str) -> None:
    statement = select(CheckoutSession).where(CheckoutSession.id == checkout_session_id)
    session = db.exec(statement).first()

    if session is None:
        raise CheckoutSessionNotFoundError(checkout_session_id)


def create_vault_token(
    db: Session,
    request: DelegatePaymentRequest,
    idempotency_key: str,
) -> DelegatePaymentResponse:
    validate_checkout_session(db, request.allowance.checkout_session_id)

    vault_token_id = generate_vault_token_id()

    payment_method_dict = request.payment_method.model_dump()
    allowance_dict = request.allowance.model_dump()
    risk_signals_list = [rs.model_dump() for rs in request.risk_signals]
    billing_address_json = None
    if request.billing_address is not None:
        billing_address_json = json.dumps(request.billing_address.model_dump())

    metadata = {
        "source": "agent_checkout",
        "merchant_id": request.allowance.merchant_id,
        "idempotency_key": idempotency_key,
    }

    vault_token = VaultToken(
        id=vault_token_id,
        idempotency_key=idempotency_key,
        payment_method_json=json.dumps(payment_method_dict, default=str),
        allowance_json=json.dumps(allowance_dict, default=str),
        billing_address_json=billing_address_json,
        risk_signals_json=json.dumps(risk_signals_list, default=str),
        metadata_json=json.dumps(metadata),
    )

    db.add(vault_token)
    db.commit()
    db.refresh(vault_token)

    return DelegatePaymentResponse(
        id=vault_token.id,
        created=vault_token.created_at,
        metadata=VaultTokenMetadata(
            source="agent_checkout",
            merchant_id=request.allowance.merchant_id,
            idempotency_key=idempotency_key,
        ),
    )


def get_vault_token(db: Session, vault_token_id: str) -> VaultToken | None:
    statement = select(VaultToken).where(VaultToken.id == vault_token_id)
    return db.exec(statement).first()


def get_allowance(vault_token: VaultToken) -> dict[str, Any]:
    result: dict[str, Any] = json.loads(vault_token.allowance_json)
    return result


def is_token_expired(vault_token: VaultToken) -> bool:
    allowance = get_allowance(vault_token)
    expires_at_str: str | None = allowance.get("expires_at")

    if expires_at_str is None:
        return False

    expires_at = datetime.fromisoformat(expires_at_str.replace("Z", "+00:00"))
    return datetime.now(expires_at.tzinfo) > expires_at
