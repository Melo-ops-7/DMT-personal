from shared.infrastructure.memory.in_memory import InMemoryStore


def test_set_get_delete():
    s = InMemoryStore()
    s.set("k", 1)
    assert s.get("k") == 1
    s.delete("k")
    assert s.get("k", default="d") == "d"


def test_ttl_expiry(monkeypatch):
    import shared.infrastructure.memory.in_memory as mem_mod

    now = 1000.0
    monkeypatch.setattr(mem_mod.time, "monotonic", lambda: now)
    s = InMemoryStore()
    s.set("k", 1, ttl_seconds=10)
    assert s.get("k") == 1
    now = 1011.0
    assert s.get("k", default="expired") == "expired"
