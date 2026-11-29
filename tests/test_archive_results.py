import json
from PIL import Image
from PIL.TiffImagePlugin import IFDRational
from scripts.archive_utils import normalized_dpi
import pytest

def test_tiff_rational_is_json_serializable():
    dpi=normalized_dpi((IFDRational(1000,1),IFDRational(1000,1)))
    assert json.loads(json.dumps(dpi))==[1000.0,1000.0]

def test_real_tiff_metadata(tmp_path):
    p=tmp_path/"test.tiff"
    Image.new("RGB",(20,20)).save(p,dpi=(1000,1000))
    with Image.open(p) as im:
        assert normalized_dpi(im.info["dpi"])==[1000.,1000.]

def test_invalid_resolution():
    with pytest.raises(ValueError):
        normalized_dpi((0,1000))
