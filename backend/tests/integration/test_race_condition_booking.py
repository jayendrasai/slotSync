"""Integration tests for Scenario 1: race-condition priority tie-break & non-degrading rule."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import pytest

from app.schemas.booking import CreateBookingRequest


@pytest.mark.asyncio
async def test_simultaneous_race_and_zero_overbooking(test_app) -> None:
    container = test_app.state.container
    meta = test_app.state.seed_meta

    loc_id = meta["locationIds"]["KKD"]
    svc_id = meta["serviceIds"][("KKD", "RTO-LR")]
    tomorrow = (datetime.now(timezone.utc).date() + timedelta(days=1)).isoformat()

    # Pre-fill 28 of 30 seats (2 active officers * 15 = 30) so 2 seats remain.
    ravi_id = meta["userIds"]["+919876543210"]
    lakshmi_id = meta["userIds"]["+919876543211"]
    suresh_id = meta["userIds"]["+919876543212"]

    for pos in range(1, 29):
        await container.db.bookings.insert_one(
            {
                "tokenNumber": f"PRE{pos:03d}",
                "citizenId": ravi_id,
                "applicantName": f"Prefill {pos}",
                "applicantPhone": "+919876543210",
                "applicantAge": 30,
                "applicantIsDisabled": False,
                "serviceId": svc_id,
                "serviceName": "License Renewal",
                "serviceCode": "RTO-LR",
                "departmentName": "RTO",
                "locationId": loc_id,
                "assignedOfficerId": None,
                "appointmentDate": tomorrow,
                "slotPeriod": "11:00-12:30",
                "queuePosition": pos,
                "priorityTier": 3,
                "priorityReason": "standard",
                "serviceFormData": {"licenseNumber": f"AP05PRE{pos:04d}", "vehicleClass": "LMV"},
                "status": "confirmed",
                "predictedWaitMinutes": 20,
                "createdAt": datetime.now(timezone.utc),
            }
        )

    same_ts = datetime.now(timezone.utc)

    async def book(cid, name, phone, age, disabled):
        req = CreateBookingRequest(
            serviceId=str(svc_id),
            locationId=str(loc_id),
            appointmentDate=tomorrow,
            slotPeriod="11:00-12:30",
            applicantName=name,
            applicantPhone=phone,
            applicantAge=age,
            applicantIsDisabled=disabled,
            serviceFormData={"licenseNumber": "AP0520200099999", "vehicleClass": "LMV"},
        )
        return await container.bookings.create_booking(
            citizen_id=str(cid),
            payload=req,
            request_ts=same_ts,
            allow_past_for_test=True,
        )

    # Simultaneous clicks: Ravi (Tier 3), Lakshmi (Tier 2), Suresh (Tier 1) competing for 2 seats!
    results = await asyncio.gather(
        book(ravi_id, "Ravi Kumar", "9876543210", 28, False),
        book(lakshmi_id, "Lakshmi Devi", "9876543211", 68, False),
        book(suresh_id, "Suresh Babu", "9876543212", 41, True),
        return_exceptions=True,
    )

    succeeded = [r for r in results if isinstance(r, dict)]
    failed = [r for r in results if isinstance(r, Exception)]

    assert len(succeeded) == 2
    assert len(failed) == 1  # Zero overbooking!
    by_name = {b["applicantName"]: b for b in succeeded}
    assert by_name["Suresh Babu"]["queuePosition"] == 29
    assert by_name["Lakshmi Devi"]["queuePosition"] == 30
    assert "Ravi Kumar" not in by_name


@pytest.mark.asyncio
async def test_non_degrading_rule_for_later_priority_booking(test_app) -> None:
    container = test_app.state.container
    meta = test_app.state.seed_meta

    loc_id = str(meta["locationIds"]["KKD"])
    svc_id = str(meta["serviceIds"][("KKD", "RTO-LR")])
    tomorrow = (datetime.now(timezone.utc).date() + timedelta(days=1)).isoformat()

    ravi_booking = await container.bookings.create_booking(
        citizen_id=str(meta["userIds"]["+919876543210"]),
        payload=CreateBookingRequest(
            serviceId=svc_id,
            locationId=loc_id,
            appointmentDate=tomorrow,
            slotPeriod="09:30-11:00",
            applicantName="Ravi Kumar",
            applicantPhone="9876543210",
            applicantAge=28,
            applicantIsDisabled=False,
            serviceFormData={"licenseNumber": "AP0520200011111", "vehicleClass": "LMV"},
        ),
        allow_past_for_test=True,
    )
    assert ravi_booking["queuePosition"] == 1

    # Later Differently Abled (Tier 1) books AFTER Ravi — Ravi MUST remain position #1.
    suresh_booking = await container.bookings.create_booking(
        citizen_id=str(meta["userIds"]["+919876543212"]),
        payload=CreateBookingRequest(
            serviceId=svc_id,
            locationId=loc_id,
            appointmentDate=tomorrow,
            slotPeriod="09:30-11:00",
            applicantName="Suresh Babu",
            applicantPhone="9876543212",
            applicantAge=41,
            applicantIsDisabled=True,
            serviceFormData={"licenseNumber": "AP0520200022222", "vehicleClass": "LMV"},
        ),
        allow_past_for_test=True,
    )
    refreshed_ravi = await container.bookings.get_booking_for_citizen(
        str(meta["userIds"]["+919876543210"]),
        ravi_booking["id"],
    )
    assert refreshed_ravi["queuePosition"] == 1
    assert suresh_booking["queuePosition"] == 2
