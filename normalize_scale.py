"""Rescale sit/jump frames so each person's face is the same size as in
their crawl frames — makes all poses render at one consistent body scale."""
import glob
import os
import numpy as np
from PIL import Image
from scipy import ndimage

OUT = r"C:\Users\Braeden\Desktop\pets\assets"


def face_width(path):
    arr = np.array(Image.open(path).convert("RGBA"))
    r, g, b, a = (arr[:, :, i].astype(int) for i in range(4))
    skin = ((r > 95) & (g > 40) & (b > 20) & (r > g) & (r > b)
            & (abs(r - g) > 15) & (a > 128))
    skin = ndimage.binary_closing(skin, structure=np.ones((5, 5)))
    lab, n = ndimage.label(skin)
    if n == 0:
        return None
    sizes = ndimage.sum(skin, lab, range(1, n + 1))
    sl = ndimage.find_objects(lab)[int(np.argmax(sizes))]
    return sl[1].stop - sl[1].start


def main():
    for i in range(1, 7):
        ref = face_width(os.path.join(OUT, f"crawl{i}_1.png"))
        for pre in ("sit", "jump"):
            probe = os.path.join(OUT, f"{pre}{i}_1.png")
            if not os.path.exists(probe):
                continue
            fw = face_width(probe)
            factor = ref / fw
            for f in sorted(glob.glob(os.path.join(OUT, f"{pre}{i}_*.png"))):
                im = Image.open(f).convert("RGBA")
                im = im.resize((max(1, int(im.width * factor)),
                                max(1, int(im.height * factor))), Image.LANCZOS)
                im.save(f)
            print(f"{pre}{i}: face {fw} -> {ref}  (x{factor:.2f})")


if __name__ == "__main__":
    main()
