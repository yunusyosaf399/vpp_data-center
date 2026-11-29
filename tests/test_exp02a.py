import numpy as np
import pytest
from experiments.exp02a import facility_kw, match_key

def test_facility_sizing():
    assert np.isclose(facility_kw(4,64,.1,1.4),394.24)
    assert facility_kw(4,1,0,1)==4
    with pytest.raises(ValueError): facility_kw(4,1,0,.9)

def test_match_key():
    assert match_key("a/LLM_H100_8GPU.csv")==match_key("b/LLM_B200_8GPU.csv")
