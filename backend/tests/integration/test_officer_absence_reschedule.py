"""Integration tests for Scenario 3: Officer absent -> overflow -> adaptive k* -> 1-tap reschedule."""

from __future__ import annotations

import pytest
from httpx import AsyncClient, ASGITransport

from app.schemas.booking import RescheduleBookingRequest
from tests.conftest import login_as


@pytest.mark.asyncio
async def test_officer_absence_triggers_adaptive_reschedule_and_1tap_accept(scenario3_app) -> None:
    container = scenario3_app.state.container
    meta = scenario3_app.state.seed_meta
    today = meta["today"]
    loc_id = meta["locationIds"]["KKD"]
    svc_id = meta["serviceIds"][("KKD", "RTO-LR")]

    # Capture WS push notifications to affected citizens.
    pushed_events: list[tuple[str, str, dict]] = []
    orig_send_user = container.ws_manager.send_user

    async def spy_send_user(user_id: str, event: str, payload: dict):
        pushed_events.append((user_id, event, payload))
        await orig_send_user(user_id, event, payload)

    container.ws_manager.send_user = spy_send_user

    transport = ASGITransport(app=scenario3_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        off2_auth = await login_as(client, "officer", "EMP_RTO_102")
        off2_headers = {"Authorization": f"Bearer {off2_auth['accessToken']}"}

        # Officer 2 marks daily attendance as absent.
        resp = await client.post(
            "/api/v1/officer/attendance",
            json={"status": "absent", "date": today},
            headers=off2_headers,
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["overflowBookingsCount"] == 7  # 22 booked -> capacity drops 30 -> 15 -> 7 overflow!

    confirmed_docs = await container.db.bookings.find(
        {"locationId": loc_id, "serviceId": svc_id, "appointmentDate": today, "slotPeriod": "11:00-12:30", "status": "confirmed"}
    ).to_list(length=50)
    overflow_docs = await container.db.bookings.find(
        {"locationId": loc_id, "serviceId": svc_id, "appointmentDate": today, "slotPeriod": "11:00-12:30", "status": "reschedule_required"}
    ).to_list(length=50)

    assert len(confirmed_docs) == 15
    assert len(overflow_docs) == 7

    # All 7 overflow citizens received instant OFFICER_ABSENT_RESCHEDULE event + valid suggestedSlot.
    reschedule_events = [e for e in pushed_events if e[1] == "OFFICER_ABSENT_RESCHEDULE"]
    assert len(reschedule_events) == 7
    for doc in overflow_docs:
        assert doc["suggestedSlot"] is not None
        assert doc["suggestedSlot"]["slotPeriod"] != "12:30-13:30"
        assert doc["suggestedSlot"]["slotPeriod"] != "11:00-12:30"

    # First overflow citizen accepts the suggested slot in 1 tap.
    sample = overflow_docs[0]
    suggested = sample["suggestedSlot"]
    accepted = await container.bookings.reschedule_booking(
        citizen_id=str(sample["citizenId"]),
        booking_id=str(sample["_id"]),
        payload=RescheduleBookingRequest(acceptSuggested=True),
        allow_past_for_test=True,
    )
    assert accepted["status"] == "confirmed"
    assert accepted["appointmentDate"] == suggested["date"]
    assert accepted["slotPeriod"] == suggested["slotPeriod"]

    # Old slot capacity remains exact (15/15, NOT decremented to 14!).
    old_sched = await container.db.slot_schedules.find_one(
        {"locationId": loc_id, "serviceId": svc_id, "date": today, "slotPeriod": "11:00-12:30"}
    )
    assert old_sched["bookedCount"] == 15
    assert old_sched["maxCapacity"] == 15
