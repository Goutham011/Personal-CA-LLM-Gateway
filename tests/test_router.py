from app.router import route, SESSION_CACHE

def test_route_simple():
    r = route("Calculate tax for 10L", [], None)
    assert r["pool"] == "cheap"
    assert "simple" in r["reason"]

def test_route_complex_keyword():
    r = route("How to use Section 80EEB for wealth planning", [], None)
    assert r["pool"] == "strong"
    assert r["reason"] == "keyword:complex"

def test_session_sticky():
    SESSION_CACHE.clear()
    r1 = route("Simple question", [], "sess1")
    r2 = route("Complex keyword HUF", [], "sess1")
    assert r1 == r2
