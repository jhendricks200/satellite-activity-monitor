"""Export the solar-trained Prithvi 300M predictions on the original Eaton grid."""
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent


def main():
    with np.load(ROOT / 'out/m4/v5/flag_maps_300M.npz') as data:
        mask = data['eaton_fire_solar']
    height, width = mask.shape
    runs = []
    # Encode runs along each row. Keep locator circles separate from the data.
    for y in np.flatnonzero(mask.any(axis=1)):
        edges = np.flatnonzero(np.diff(mask[y].astype(int), prepend=0, append=0))
        for start, end in edges.reshape(-1, 2):
            runs.append(f'M{start} {y}h{end-start}v1H{start}Z')
    if mask.shape != (1574, 2043) or mask.sum() != 450:
        raise ValueError('Check the Eaton comparison and locator circles against the new export.')
    body = ''.join(runs)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
           f'preserveAspectRatio="none"><path fill="#ffde36" d="{body}"/></svg>\n')
    (ROOT / 'site/eaton-300m.svg').write_text(svg)


if __name__ == '__main__':
    main()
