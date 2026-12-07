"""The shared pieces of homes and towns (design 0028, S3): outdoor's FAO-56 reference ET, lawn term and turf bucket, and
residential's homes and loads."""
import datetime as dt

import pytest

from waterledger_models.users import outdoor, residential


# --- outdoor ----------------------------------------------------------------------------------------------------------
def test_reference_et_reproduces_fao56_examples():
    # FAO-56 example 18: Uccle (Brussels), 6 July, 3.9 mm a day
    assert outdoor.reference_et(21.5, 12.3, 50.8, 187, ea=1.409, rs_mj=22.07, u=2.78, wind_height_m=10, elevation_m=100) == \
        pytest.approx(3.9, abs=0.05)
    # FAO-56 example 17: Bangkok, April (monthly, G left out here), 5.72 mm a day
    assert outdoor.reference_et(34.8, 25.6, 13.73, 105, ea=2.85, rs_mj=22.65, u=2.0, elevation_m=2) == pytest.approx(5.72, abs=0.1)


def test_reference_et_input_wins_and_fallbacks_are_finite():
    d = dt.date(2020, 7, 1)
    assert outdoor.day_eto(outdoor.Day(tmax=30, tmin=15, eto=4.2), d, 42.0) == 4.2
    x = outdoor.day_eto(outdoor.Day(tmax=30, tmin=15), d, 42.0)          # no humidity, sun or wind: FAO-56's fallbacks
    assert 3.0 < x < 8.0
    assert outdoor.day_eto(outdoor.Day(), d, 42.0) == 0.0                # no weather, no outdoor water [A]


def test_lawn_skips_rain_days_and_bucket_irrigates_at_raw():
    assert outdoor.lawn_mm(5.0, 3.0, 0.0, 0.5, 0.95, 2.5) == 0.0
    assert outdoor.lawn_mm(5.0, 0.0, 1.0, 0.5, 0.95, 2.5) == pytest.approx(0.5 * (0.95 * 5.0 - 1.0))
    assert outdoor.lawn_mm(5.0, 0.0, 0.0, 0.5, 1.0, 0.0) == 2.5 and outdoor.lawn_mm(5.0, 0.1, 0.0, 0.5, 1.0, 0.0) == 0.0   # skip 0: every rain day
    b = outdoor.Bucket(taw_mm=100.0, p=0.4, kc=0.95)
    dr, irr, et, dp = b.step(39.0, 0.0, 5.0)
    assert irr == pytest.approx(39.0 + 0.95 * 5.0) and dr == 0.0 and et == pytest.approx(4.75)
    dr, irr, et, dp = b.step(10.0, 30.0, 4.0)
    assert irr == 0.0 and dp == pytest.approx(30.0 - 10.0 - 3.8) and dr == 0.0


# --- residential ------------------------------------------------------------------------------------------------------
def test_pool_refill_sums_to_its_share_over_the_opening():
    h = residential.Homes.from_config({"pool_share": 0.1, "pool_season": ("09-01", "09-02"), "season": ("09-01", "09-02")})
    total = sum(h.summer_m3(dt.date(2021, 5, 1) + dt.timedelta(days=i), 100, 250, 0.0, 0.0, 0.0)[1] for i in range(60))
    assert total == pytest.approx(100 * 0.1 * residential.POOL_VOLUME_M3 * residential.POOL_REFILL)


def test_residential_refuses_unknown_settings_and_loads_are_sourced():
    with pytest.raises(ValueError):
        residential.Homes.from_config({"indoor_gpd": 50})
    h = residential.Homes()
    assert h.indoor_m3(1) == pytest.approx(58.6 * 3.785411784e-3)
    assert h.nitrogen_kg_day(365.25) == pytest.approx(5.0)
    assert residential.load_of("nitrate") == "nitrogen" and residential.load_of("chloride") == "chloride"
    assert residential.load_of("iron") is None
