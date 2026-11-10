"""Tests for auto-router with improved classification."""
from app.router import route, clear_sessions, _classify_prompt, get_session_count


def test_route_simple():
    r = route("Calculate tax for 10L", [], None)
    assert r["pool"] == "cheap"
    assert "simple" in r["reason"]
    assert r["routing_latency_ms"] < 10  # Well under 10ms target


def test_route_complex_keyword():
    r = route("How to use Section 80EEB for wealth planning with HUF", [], None)
    assert r["pool"] == "strong"
    assert len(r["reason"]) > 0


def test_route_long_prompt():
    long_prompt = "This is a very long prompt that exceeds the normal length threshold and contains detailed information about complex tax planning strategies involving multiple family members and various investment vehicles." * 3
    r = route(long_prompt, [], None)
    assert r["pool"] == "strong"
    assert "long-prompt:" in r["reason"]


def test_route_code_detected():
    r = route("Write a function to calculate compound interest ```python\ndef calc()\n```", [], None)
    assert r["pool"] == "strong"
    assert "code-detected" in r["reason"]


def test_route_multi_tool_indicator():
    r = route("Compare SIP vs fixed deposit for 5 year period versus mutual funds", [], None)
    assert r["pool"] == "strong"
    assert "multi-option-analysis" in r["reason"]


def test_route_tools_override():
    r = route("Simple tax question", ["tax_calculator", "lookup"], None)
    assert r["pool"] == "strong"
    assert "tools-required" in r["reason"]


def test_session_sticky():
    clear_sessions()
    
    # First request sets session
    r1 = route("Simple question", [], "sess-test-1")
    assert r1["pool"] == "cheap"
    
    # Second request with same session gets same result
    r2 = route("Different but simple content", [], "sess-test-1")
    assert r2["pool"] == "cheap"
    assert "session-sticky" in r2["reason"]
    
    clear_sessions()


def test_session_not_shared():
    clear_sessions()
    
    r1 = route("Simple question", [], "sess-a")
    r2 = route("Complex wealth strategy HUF", [], "sess-b")
    
    assert r1["pool"] == "cheap"
    assert r2["pool"] == "strong"
    assert r1["reason"] != r2["reason"]
    
    clear_sessions()


def test_session_count():
    clear_sessions()
    initial = get_session_count()
    
    route("test", [], "sess-1")
    assert get_session_count() == initial + 1
    
    route("test2", [], "sess-2")
    assert get_session_count() == initial + 2
    
    clear_sessions()
    assert get_session_count() == initial


def test_classification_details():
    # Complex keywords should route to strong
    pool, reason = _classify_prompt("What are the benefits of HUF?", [])
    assert pool == "strong", f"Expected strong, got {pool} (reason: {reason})"
    
    # Long prompt should route to strong
    pool, reason = _classify_prompt("A" * 600, [])
    assert pool == "strong", f"Expected 'strong', got '{pool}' for long prompt (reason: {reason})"
    
    # Simple question should route to cheap
    pool, reason = _classify_prompt("What is tax?", [])
    assert pool == "cheap", f"Expected 'cheap', got '{pool}' for simple prompt (reason: {reason})"
