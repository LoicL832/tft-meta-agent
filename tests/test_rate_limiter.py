import time

from src.riot_client import RateLimiter, _parse_limits


def test_parse_limits():
    assert _parse_limits("20:1,100:120") == [(20, 1), (100, 120)]
    assert _parse_limits(None) == []


def test_limiter_respects_window():
    lim = RateLimiter([(5, 1)], margin=1.0)
    t0 = time.monotonic()
    for _ in range(10):
        lim.wait()
    # 10 appels à 5/s : au moins ~1 s d'attente
    assert time.monotonic() - t0 >= 0.95


def test_limiter_multiple_windows():
    lim = RateLimiter([(100, 1), (3, 1)], margin=1.0)
    t0 = time.monotonic()
    for _ in range(4):
        lim.wait()
    assert time.monotonic() - t0 >= 0.95  # la fenêtre la plus stricte s'applique
