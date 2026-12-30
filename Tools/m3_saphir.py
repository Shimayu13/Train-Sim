"""Optional private E261 exterior assets for the local Train-Sim checkout."""
from functools import lru_cache
from pathlib import Path
import numpy as np

ASSET = Path(__file__).resolve().parents[1] / 'Local' / 'M3' / 'Passing' / 'E261' / 'exterior.npz'

def available():
    return ASSET.is_file()

@lru_cache(maxsize=1)
def _load():
    with np.load(ASSET, allow_pickle=False) as stock:
        offsets = stock['offsets']
        assert offsets.shape == (8,) and offsets[0] == 0
        assert np.all((19 < np.diff(offsets)) & (np.diff(offsets) < 23))
        models = {}
        for i in range(1, 9):
            role = f'{i:02}'
            data = stock[role]
            assert data.dtype == '<u4' and data.ndim == 2 and data.shape[1] == 4
            assert len(data) > 0 and len(data) % 3 == 0
            assert np.isfinite(data.view('<f4')[:, :3]).all()
            models[role] = data.tobytes()
        return offsets, models

def spacing(index):
    return float(_load()[0][index])

def mesh(role):
    return _load()[1][role]

