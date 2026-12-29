"""Embed photos with SigLIP 2 for the label check (see model_check.py).

Usage: python model_embed.py MODEL_DIR OUT.npz LIST.tsv
LIST.tsv lines: specimen<TAB>key<TAB>path. Already-embedded paths are skipped, so runs can resume.
"""
import sys, time
from pathlib import Path
import numpy as np, torch
from PIL import Image
from transformers import AutoImageProcessor, SiglipVisionModel

mdir, out, lst = sys.argv[1:4]
torch.set_num_threads(4)
# Vision half only: the text half is three times larger and is not needed here.
model = SiglipVisionModel.from_pretrained(mdir).eval()
proc = AutoImageProcessor.from_pretrained(mdir)
rows = [l.rstrip("\n").split("\t") for l in open(lst, encoding="utf-8") if l.strip()]
done = {}
if Path(out).exists():
    z = np.load(out, allow_pickle=False)
    done = dict(zip(z["path"].tolist(), z["emb"]))
todo = [p for _, _, p in rows if p not in done]
t = time.time()


def vec(o):
    o = o if torch.is_tensor(o) else o.pooler_output
    return torch.nn.functional.normalize(o, dim=-1).numpy()


def save():
    np.savez(out, path=np.array(list(done)), emb=np.stack(list(done.values())))


def load(p):
    im = Image.open(p).convert("RGB")
    # Pad to a square so long specimens are not squashed.
    s = max(im.size)
    sq = Image.new("RGB", (s, s), (128, 128, 128))
    sq.paste(im, ((s - im.width) // 2, (s - im.height) // 2))
    return sq


with torch.inference_mode():
    for i in range(0, len(todo), 8):
        b = todo[i:i + 8]
        e = vec(model(**proc(images=[load(p) for p in b], return_tensors="pt")))
        done.update(zip(b, e))
        if i % 80 == 0:
            save(); print(i + len(b), "/", len(todo), f"{time.time() - t:.0f}s", flush=True)
if done:
    save()
print("embedded", len(todo), f"in {time.time() - t:.0f}s")
