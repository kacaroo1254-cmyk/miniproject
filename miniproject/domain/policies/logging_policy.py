def should_log(now: float, last_logged_at: float | None, interval: float) -> bool:
    return last_logged_at is None or now - last_logged_at >= interval

