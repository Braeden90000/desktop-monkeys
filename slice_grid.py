"""Slice a grid sprite sheet (rows = people, cols = animation frames, white
background) into transparent per-frame PNGs: assets/<prefix><row>_<col>.png

Figures are found as 2D connected blobs, then clustered into rows — robust
to diagonal poses whose bounding rows overlap vertically."""
import glob
import os
import sys
import numpy as np
from PIL import Image
from rembg import remove, new_session
from scipy import ndimage

OUT = r"C:\Users\Braeden\Desktop\pets\assets"


def main(path, prefix):
    session = new_session("birefnet-general-lite")
    src = Image.open(path).convert("RGB")
    rgb = np.array(src)
    mask = rgb.astype(int).sum(axis=2) < 690          # non-white
    mask = ndimage.binary_closing(mask, structure=np.ones((5, 5)))
    lab, n = ndimage.label(mask)
    figs = []
    for k, sl in enumerate(ndimage.find_objects(lab), 1):
        if sl is None or (lab[sl] == k).sum() < 1500:
            continue
        figs.append({"k": k, "y0": sl[0].start, "y1": sl[0].stop,
                     "x0": sl[1].start, "x1": sl[1].stop})
    # cluster into rows: same row when y-ranges overlap >30% of the smaller
    figs.sort(key=lambda f: f["y0"])
    rows = []
    for f in figs:
        for row in rows:
            ov = min(f["y1"], row["y1"]) - max(f["y0"], row["y0"])
            if ov > 0.3 * min(f["y1"] - f["y0"], row["y1"] - row["y0"]):
                row["figs"].append(f)
                row["y0"], row["y1"] = min(row["y0"], f["y0"]), max(row["y1"], f["y1"])
                break
        else:
            rows.append({"y0": f["y0"], "y1": f["y1"], "figs": [f]})
    rows.sort(key=lambda r: r["y0"])
    print(f"{len(rows)} rows: {[len(r['figs']) for r in rows]} frames")
    for ri, row in enumerate(rows, 1):
        for old in glob.glob(os.path.join(OUT, f"{prefix}{ri}_*.png")):
            os.remove(old)
        for ci, f in enumerate(sorted(row["figs"], key=lambda g: g["x0"]), 1):
            y0, y1 = max(0, f["y0"] - 8), min(src.height, f["y1"] + 8)
            x0, x1 = max(0, f["x0"] - 8), min(src.width, f["x1"] + 8)
            piece = rgb[y0:y1, x0:x1].copy()
            other = (lab[y0:y1, x0:x1] != 0) & (lab[y0:y1, x0:x1] != f["k"])
            piece[ndimage.binary_dilation(other, iterations=3)] = 255
            cut = np.array(remove(Image.fromarray(piece), session=session).convert("RGBA"))
            ys, xs = np.where(cut[:, :, 3] > 10)
            if ys.size == 0:
                continue
            img = Image.fromarray(cut[ys.min():ys.max() + 4, xs.min():xs.max() + 4])
            img.save(os.path.join(OUT, f"{prefix}{ri}_{ci}.png"))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
