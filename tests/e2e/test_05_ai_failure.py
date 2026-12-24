"""Done when 5: when the AI service fails the case still reaches REHAB_ALLOCATED as MANUAL_REVIEW.
Also: a screenshot that cannot be analysed is logged for staff and the customer is not asked for another image."""
import pytest

import lib


def test_ai_failure_ends_in_manual_review():
    c = lib.make_case("FIELD_DISPATCHED", field_agent_name="Ramesh")
    lib.fake_config(ai_fail=True)
    status, text = lib.hook("field-collected", {"loan_id": c.loan_id, "amount": 12400})
    assert 200 <= status < 300, (status, text)

    lib.wait_status(c, ("REHAB_ALLOCATED",), 60)
    row = c.row()
    assert row["ai_resolution_path"] == "MANUAL_REVIEW"
    assert row["ai_case_summary"], "no summary"
    assert row["ai_case_summary"] != lib.fake("GET", "/config")["case_summary"], "the summary pretends the AI answered"
    gateway = [r for r in lib.fake_requests("ai-gateway.e2e.test")]
    assert gateway and all(r["status"] == 500 for r in gateway), "the AI service was not asked, or did not fail"
    analysis = c.events("analysis")
    assert analysis and not analysis[-1]["ok"], analysis


def asked_for_clearer_image(c):
    return [m for m in lib.messages(to=c.phone) if "clearer image" in lib.body_of(m)]


@pytest.mark.parametrize("fake_settings, media_path", [
    ({"ai_fail": ["ocr_analysis"]}, "Messages/MM1/Media/ME1"),
    ({}, "Messages/MM1/NoSuchThing"),          # the fake answers 404: the download fails
], ids=["ai-service-fails", "download-fails"])
def test_an_unreadable_screenshot_is_logged_not_blamed_on_the_customer(fake_settings, media_path):
    c = lib.make_case("REASON_DISCOVERED")
    lib.fake_config(**fake_settings)
    status, text = lib.send_screenshot(c.phone, media_path)
    assert 200 <= status < 300, (status, text)
    events = lib.wait_for(lambda: [e for e in c.events("analysis") if not e["ok"]], 60, "the failure in the case history")
    assert "could not be analysed" in events[0]["detail"] and "staff should review" in events[0]["detail"]
    lib.quiesce()
    assert c.status == "REASON_DISCOVERED"
    assert not asked_for_clearer_image(c), "the customer was asked for another image although the image was fine"


def test_a_blurry_screenshot_still_asks_for_a_clearer_image():
    c = lib.make_case("REASON_DISCOVERED")
    lib.fake_config(ocr_confidence=0.3)
    status, text = lib.send_screenshot(c.phone)
    assert 200 <= status < 300, (status, text)
    lib.wait_for(lambda: asked_for_clearer_image(c), 60, "the request for a clearer image")
    lib.quiesce()
    assert c.status == "REASON_DISCOVERED"
    assert not [e for e in c.events("analysis") if not e["ok"]]
