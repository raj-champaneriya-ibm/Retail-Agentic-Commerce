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

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src.payment.config import PaymentSettings, get_payment_settings

psp_bearer_scheme = HTTPBearer(auto_error=False)


def verify_psp_api_key(
    settings: Annotated[PaymentSettings, Depends(get_payment_settings)],
    bearer_credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(psp_bearer_scheme)
    ] = None,
    x_api_key: Annotated[str | None, Header(alias="X-API-Key")] = None,
) -> str:
    api_key: str | None = None

    if bearer_credentials is not None:
        api_key = bearer_credentials.credentials
    elif x_api_key is not None:
        api_key = x_api_key

    if api_key is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "type": "unauthorized",
                "code": "missing_api_key",
                "message": "PSP API key is required. Provide via 'Authorization: Bearer <key>' or 'X-API-Key' header.",
            },
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not settings.psp_api_key:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "type": "internal_error",
                "code": "configuration_error",
                "message": "PSP API key not configured on server.",
            },
        )

    if api_key != settings.psp_api_key:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "type": "forbidden",
                "code": "invalid_api_key",
                "message": "Invalid PSP API key.",
            },
        )

    return api_key
