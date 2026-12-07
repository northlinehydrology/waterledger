"""Basin Ledger's per-user cost: WaterUser.advance_day on a daily-step synthetic user, as for one component per home."""
import time, tempfile, os
from basinledger.users import WaterUser
from basinledger.testing import SyntheticUser
cfg = os.path.join(tempfile.mkdtemp(), "u.toml"); open(cfg, "w", encoding="utf-8").write("time_step = 86400.0\n")
N, D = 2000, 30
users = [WaterUser(f"h{i}", SyntheticUser(), cfg) for i in range(N)]
t = time.perf_counter()
for d in range(D):
    for u in users:
        u.advance_day(d)
dt = time.perf_counter() - t
print(f"{dt / (N * D) * 1e6:.0f} us per user-day; 22,300 users: {22300 * dt / (N * D):.2f} s a day; 58,000: {58000 * dt / (N * D):.2f} s a day")
