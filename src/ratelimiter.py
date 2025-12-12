import time

class RateLimiter:
    def __init__(self, cooldown_seconds=10):
        self.cooldown = cooldown_seconds
        self.user_timestamps = {}

    def allowed(self, user_id):
        now = time.time()
        last = self.user_timestamps.get(user_id, 0)

        if now - last >= self.cooldown:
            self.user_timestamps[user_id] = now
            return True
        return False


# Rate limiter instance for /ask
ask_command_limiter = RateLimiter(10)  # 10 sec cooldown
