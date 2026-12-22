"""Integration tests for Scenario 2: pooled dispatch, Complete (rolling D), No-Show & WS shift."""

from __future__ import annotations

import pytest

from app.core.exceptions import GracePeriodActiveError
from app.schemas.booking import CreateBookingRequest
from app.schemas.officer import CallNextRequest, NoShowRequest


@pytest.mark.asyncio
async def test_pooled_call_next_complete_and_noshow_grace(test_app) -> None:
    container = test_app.state.container
    meta = test_app.state.seed_meta

    loc_id = str(meta["locationIds"]["KKD"])
    svc_id = str(meta["serviceIds"][("KKD", "RTO-LR")])
    today = meta["today"]
    off1 = str(meta["officerIds"]["EMP_RTO_101"])
    off2 = str(meta["officerIds"]["EMP_RTO_102"])

    created = []
    for i in range(4):
        b = await container.bookings.create_booking(
            citizen_id=str(meta["userIds"]["+919876543210"]),
            payload=CreateBookingRequest(
                serviceId=svc_id,
                locationId=loc_id,
                appointmentDate=today,
                slotPeriod="11:00-12:30",
                applicantName=f"Citizen {i + 1}",
                applicantPhone="9876543210",
                applicantAge=30,
                applicantIsDisabled=False,
                serviceFormData={"licenseNumber": f"AP052020000000{i}", "vehicleClass": "LMV"},
            ),
            allow_past_for_test=True,
        )
        created.append(b)

    # Pooled dispatch: Officer 1 and Officer 2 claim distinct consecutive tokens atomically.
    c1 = await container.officers.call_next(
        officer_id=off1,
        payload=CallNextRequest(serviceId=svc_id, appointmentDate=today, slotPeriod="11:00-12:30"),
    )
    c2 = await container.officers.call_next(
        officer_id=off2,
        payload=CallNextRequest(serviceId=svc_id, appointmentDate=today, slotPeriod="11:00-12:30"),
    )
    assert c1["tokenNumber"] != c2["tokenNumber"]

    # Grace period active blocks strict no-show.
    with pytest.raises(GracePeriodActiveError):
        await container.officers.mark_no_show(
            officer_id=off2,
            booking_id=c2["id"],
            payload=NoShowRequest(overrideGrace=False),
        )

    # Dev override marks no-show and shifts remaining waiting tokens forward.
    ns = await container.officers.mark_no_show(
        officer_id=off2,
        booking_id=c2["id"],
        payload=NoShowRequest(overrideGrace=True, reason="Test grace override"),
    )
    assert ns["status"] == "no_show"

    # Completing c1 updates rolling average duration and shifts queue again.
    comp = await container.officers.complete_booking(officer_id=off1, booking_id=c1["id"])
    assert comp["status"] == "completed"
    assert comp["completedAt"] is not None

    remaining_3 = await container.bookings.get_booking_for_citizen(
        str(meta["userIds"]["+919876543210"]),
        created[2]["id"],
    )
    remaining_4 = await container.bookings.get_booking_for_citizen(
        str(meta["userIds"]["+919876543210"]),
        created[3]["id"],
    )
    assert remaining_3["queuePosition"] == 1
    assert remaining_4["queuePosition"] == 2
