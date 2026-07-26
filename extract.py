"""Extract the 6 people from the white-background lineup as transparent sprites."""
import os
import numpy as np
from PIL import Image
from rembg import remove, new_session
from scipy import ndimage

SRC = r"C:\Users\Braeden\Desktop\pets\source.png"
OUT = r"C:\Users\Braeden\Desktop\pets\assets"


def main():
    os.makedirs(OUT, exist_ok=True)
    src = Image.open(SRC).convert("RGB")
    arr = np.array(src)

    # find the 6 figures: columns containing any clearly non-white pixel
    nonwhite = (arr.astype(int).sum(axis=2) < 690).any(axis=0)
    labels, n = ndimage.label(nonwhite)
    spans = [np.where(labels == i)[0] for i in range(1, n + 1)]
    spans = [(s.min(), s.max()) for s in spans if s.size > 40]  # drop specks
    spans.sort()
    print(f"found {len(spans)} figures")
    assert len(spans) == 6, spans

    session = new_session("birefnet-general-lite")
    for i, (x0, x1) in enumerate(spans, 1):
        pad = 12
        crop = src.crop((max(0, x0 - pad), 0, min(src.width, x1 + pad), src.height))
        cut = np.array(remove(crop, session=session).convert("RGBA"))
        carr = np.array(crop)
        RECOVER_SHOES = False
        # recover white sneakers the model missed, but only in the shoe zone
        # (bottom quarter) so enclosed arm/torso gaps higher up stay transparent
        if RECOVER_SHOES:
            h = carr.shape[0]
            shoe_zone = np.zeros(carr.shape[:2], dtype=bool)
            shoe_zone[int(h * 0.75):, :] = True
            nonwhite = carr.astype(int).sum(axis=2) < 660
            solid = ((cut[:, :, 3] > 128) | nonwhite) & shoe_zone
            solid = ndimage.binary_closing(solid, structure=np.ones((9, 9)))
            solid = ndimage.binary_fill_holes(solid)
            # drop stray specks (shadows, dust) not big enough to be a shoe
            lab, nn = ndimage.label(solid)
            if nn > 1:
                sizes = ndimage.sum(solid, lab, range(1, nn + 1))
                keep_ids = [i + 1 for i in range(nn) if sizes[i] > 400]
                solid = np.isin(lab, keep_ids)
            cut[:, :, 3] = np.where(solid, 255, cut[:, :, 3])
        cut[:, :, :3] = carr
        ys, xs = np.where(cut[:, :, 3] > 10)
        p = 4
        img = Image.fromarray(cut[max(0, ys.min()-p):ys.max()+p, max(0, xs.min()-p):xs.max()+p])
        img.save(f"{OUT}\\person{i}.png")
        print(f"person{i}", img.size)


if __name__ == "__main__":
    main()
