"""Integration tests for OTP registration, JWT authentication, and RBAC enforcement."""

from __future__ import annotations

import pytest
from httpx import AsyncClient

from tests.conftest import login_as


@pytest.mark.asyncio
async def test_citizen_registration_and_rbac(client: AsyncClient) -> None:
    # Unauthenticated access rejected (fail-closed)
    assert (await client.get("/api/v1/bookings/my")).status_code == 401
    assert (await client.get("/api/v1/admin/analytics")).status_code == 401

    # Full OTP citizen signup
    otp_send = await client.post("/api/v1/auth/otp/send", json={"phone": "9988776655", "purpose": "citizen_register"})
    assert otp_send.status_code == 200
    dev_otp = otp_send.json()["devOtp"]

    otp_verify = await client.post(
        "/api/v1/auth/otp/verify",
        json={"phone": "9988776655", "otp": dev_otp, "purpose": "citizen_register"},
    )
    assert otp_verify.status_code == 200
    ver_token = otp_verify.json()["verificationToken"]

    reg = await client.post(
        "/api/v1/auth/citizen/register",
        json={
            "name": "Meena Reddy",
            "phone": "9988776655",
            "otpVerificationToken": ver_token,
            "email": "meena@example.in",
            "password": "Password@123",
            "confirmPassword": "Password@123",
            "age": 31,
            "isDisabled": False,
        },
    )
    assert reg.status_code == 201, reg.text
    cit_headers = {"Authorization": f"Bearer {reg.json()['accessToken']}"}

    # Citizen cannot hit officer or admin endpoints
    assert (await client.get("/api/v1/officer/queue", headers=cit_headers)).status_code == 403
    assert (await client.get("/api/v1/admin/analytics", headers=cit_headers)).status_code == 403

    # Changing phone without OTP fails closed
    bad_phone = await client.patch("/api/v1/users/me", json={"phone": "9988776600"}, headers=cit_headers)
    assert bad_phone.status_code == 400


@pytest.mark.asyncio
async def test_unapproved_officer_blocked_until_admin_approves(client: AsyncClient, test_app) -> None:
    meta = test_app.state.seed_meta
    # Pending officer cannot log in
    blocked = await client.post(
        "/api/v1/auth/officer/login",
        json={"employeeId": "EMP_RTO_901", "password": "Password@123"},
    )
    assert blocked.status_code == 403

    admin_auth = await login_as(client, "admin", "admin@slotsync.gov.in")
    admin_headers = {"Authorization": f"Bearer {admin_auth['accessToken']}"}

    officer_id = str(meta["officerIds"]["EMP_RTO_901"])
    approved = await client.patch(
        f"/api/v1/admin/officers/{officer_id}/approve",
        json={"isApproved": True, "counterNumber": 3},
        headers=admin_headers,
    )
    assert approved.status_code == 200
    assert approved.json()["isApproved"] is True

    # Approved officer can now login
    ok_login = await client.post(
        "/api/v1/auth/officer/login",
        json={"employeeId": "EMP_RTO_901", "password": "Password@123"},
    )
    assert ok_login.status_code == 200
