import numpy as np
import pandas as pd
import pytest
from experiments.exp02b import utc_index, market_values, cost_eur

def labels(t):
    return [x.strftime("%b %d, %Y %I:%M %p") for x in t]

@pytest.mark.parametrize("start",["2025-10-25 23:00","2026-03-28 23:00"])
def test_dst(start):
    truth=pd.date_range(start,periods=32,freq="15min",tz="UTC")
    local=truth.tz_convert("Europe/Berlin")
    assert utc_index(labels(local)).equals(truth)

def test_price_units():
    assert np.isclose(cost_eur(1000,100),25)
    assert np.isclose(cost_eur(1000,-100),-25)

def test_numeric_validation():
    v=market_values(pd.Series(["1,234.50","-499.99","1,2","-",""]))
    assert np.allclose(v.iloc[:2],[1234.5,-499.99])
    assert v.iloc[2:].isna().all()

def test_missing_interval_rejected():
    with pytest.raises(ValueError):utc_index(["Sep 30, 2025 11:00 PM","Sep 30, 2025 11:30 PM"])
