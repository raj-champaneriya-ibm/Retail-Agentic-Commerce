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

from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlmodel import Session

from src.payment.api.dependencies import verify_psp_api_key
from src.payment.api.schemas import (
    CreatePaymentIntentRequest,
    DelegatePaymentRequest,
    DelegatePaymentResponse,
    PaymentIntentResponse,
)
from src.payment.db.database import get_session
from src.payment.services.idempotency import (
    check_idempotency,
    compute_request_hash,
    store_idempotency_response,
)
from src.payment.services.payment_intent import (
    AmountExceedsAllowanceError,
    CurrencyMismatchError,
    VaultTokenConsumedError,
    VaultTokenExpiredError,
    VaultTokenNotFoundError,
    create_and_process_payment_intent,
)
from src.payment.services.vault_token import (
    CheckoutSessionNotFoundError,
    create_vault_token,
)

router = APIRouter(
    prefix="/agentic_commerce",
    tags=["agentic_commerce"],
)


@router.post(
    "/delegate_payment",
    description="Delegate a payment method and receive a single-use vault token.",
    response_model=DelegatePaymentResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        201: {"description": "Vault token created successfully"},
        401: {"description": "Missing API key"},
        403: {"description": "Invalid API key"},
        404: {"description": "Checkout session not found"},
        409: {"description": "Idempotency conflict"},
        422: {"description": "Validation error"},
    },
)
def delegate_payment(
    request_data: DelegatePaymentRequest,
    db: Annotated[Session, Depends(get_session)],
    _api_key: Annotated[str, Depends(verify_psp_api_key)],
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
) -> DelegatePaymentResponse:
    request_body = request_data.model_dump()
    request_hash = compute_request_hash(
        "POST", "/agentic_commerce/delegate_payment", request_body
    )

    idempotency_result = check_idempotency(db, idempotency_key, request_hash)

    if idempotency_result.is_conflict:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "type": "conflict",
                "code": "request_not_idempotent",
                "message": "Request body differs from previous request with same Idempotency-Key.",
            },
        )

    if idempotency_result.is_cached:
        return DelegatePaymentResponse.model_validate(idempotency_result.cached_body)

    try:
        response = create_vault_token(db, request_data, idempotency_key)
    except CheckoutSessionNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "type": "not_found",
                "code": "checkout_session_not_found",
                "message": str(e),
                "param": "allowance.checkout_session_id",
            },
        ) from e

    response_body = response.model_dump()
    store_idempotency_response(db, idempotency_key, request_hash, 201, response_body)

    return response


@router.post(
    "/create_and_process_payment_intent",
    description="Charge a vault token within its allowance. Consumes the token.",
    response_model=PaymentIntentResponse,
    status_code=status.HTTP_200_OK,
    responses={
        200: {"description": "Payment processed successfully"},
        401: {"description": "Missing API key"},
        403: {"description": "Invalid API key"},
        404: {"description": "Vault token not found"},
        409: {"description": "Vault token already consumed"},
        410: {"description": "Vault token expired"},
        422: {"description": "Validation error (amount/currency)"},
    },
)
def process_payment_intent(
    request_data: CreatePaymentIntentRequest,
    db: Annotated[Session, Depends(get_session)],
    _api_key: Annotated[str, Depends(verify_psp_api_key)],
) -> PaymentIntentResponse:
    try:
        response = create_and_process_payment_intent(db, request_data)
    except VaultTokenNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "type": "not_found",
                "code": "vault_token_not_found",
                "message": str(e),
                "param": "vault_token",
            },
        ) from e
    except VaultTokenConsumedError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "type": "conflict",
                "code": "vault_token_consumed",
                "message": str(e),
                "param": "vault_token",
            },
        ) from e
    except VaultTokenExpiredError as e:
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail={
                "type": "gone",
                "code": "vault_token_expired",
                "message": str(e),
                "param": "vault_token",
            },
        ) from e
    except AmountExceedsAllowanceError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "type": "invalid_request",
                "code": "amount_exceeds_allowance",
                "message": str(e),
                "param": "amount",
            },
        ) from e
    except CurrencyMismatchError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "type": "invalid_request",
                "code": "currency_mismatch",
                "message": str(e),
                "param": "currency",
            },
        ) from e

    return response
