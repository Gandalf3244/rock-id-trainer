"""Second opinion on photo labels from SigLIP 2 embeddings.

Usage: python model_check.py MODEL_DIR EMB.npz LIST.tsv [REPORT.tsv]

Two independent scores per photo:
  zero : zero-shot, the photo against a text prompt for each specimen name
  probe: a classifier trained on the other source-confirmed photos. The photo itself and every
         other shot of the same specimen/locality series are held out, so it cannot just memorise.
LIST.tsv keys start with "ok|", "BAD|" (rejected: never trained on) or "new|" (candidate: never trained on).
"""
import json, re, sys
import numpy as np, torch
from transformers import AutoTokenizer, SiglipTextModel

mdir, emb, lst = sys.argv[1:4]
report = sys.argv[4] if len(sys.argv) > 4 else None
LAM = 0.3  # ridge strength
specs = json.load(open("specimens.json", encoding="utf-8"))
ids = [s["id"] for s in specs]
col = {i: k for k, i in enumerate(ids)}
z = np.load(emb)
E = dict(zip(z["path"].tolist(), z["emb"]))
rows = [l.rstrip("\n").split("\t") for l in open(lst, encoding="utf-8") if l.strip()]
rows = [r for r in rows if r[2] in E]
X = np.stack([E[r[2]] for r in rows])
y = np.array([col[r[0]] for r in rows])
kind = np.array([r[1].split("|", 1)[0] for r in rows])
title = [r[1].split("|", 1)[1] for r in rows]


def series(t):
    t = re.sub(r"\.\w+$", "", t.lower())
    t = re.sub(r"\((\d{6,})\)", "", t)
    t = re.sub(r"[\s_-]*\d*[a-z]{0,3}$", "", t) if not re.search(r"-\d{4,}$", t) else t
    return re.sub(r"\W+", " ", t).strip()


groups = np.array([series(t) for t in title])

# zero-shot
from pathlib import Path
cache = Path("cache/text_emb.npy")
model = None if cache.exists() else SiglipTextModel.from_pretrained(mdir).eval()
tok = AutoTokenizer.from_pretrained(mdir)
TPL = ["a photo of {n}.", "a photo of {n}, a {k} specimen.", "a hand sample of {n} {k}."]
Z = np.zeros((len(ids), X.shape[1]))
with torch.inference_mode():
    for s in specs if model else []:
        names = [p.strip() for p in s["name"].split("/")]
        txt = [t.format(n=n.lower(), k=s["kind"].lower()) for n in names for t in TPL]
        o = model(input_ids=tok(txt, padding="max_length", max_length=64, truncation=True, return_tensors="pt")["input_ids"]).pooler_output
        v = torch.nn.functional.normalize(o, dim=-1).mean(0).numpy()
        Z[col[s["id"]]] = v / np.linalg.norm(v)
if model:
    np.save(cache, Z)
Z = np.load(cache)
zs = X @ Z.T

# probe: ridge classifier in its dual form, so each series' held-out score has an exact solution
ok = kind == "ok"
oi, rest = np.where(ok)[0], np.where(~ok)[0]
Y = np.eye(len(ids))[y[oi]]
mu = X[oi].mean(0)
K = (X - mu) @ (X[oi] - mu).T
A = np.linalg.inv(K[oi] + LAM * np.eye(len(oi)))
H = K[oi] @ A
F = H @ Y
P = np.zeros((len(rows), len(ids)))
for g in np.unique(groups[oi]):
    m = np.where(groups[oi] == g)[0]
    P[oi[m]] = Y[m] - np.linalg.solve(np.eye(len(m)) - H[np.ix_(m, m)], Y[m] - F[m])
for i in rest:
    # a rejected or new photo may share a series with a training photo: hold that series out too
    m = np.where(groups[oi] != groups[i])[0]
    if len(m) == len(oi):
        P[i] = K[i] @ A @ Y
    else:
        P[i] = K[i, m] @ np.linalg.solve(K[np.ix_(oi[m], m)] + LAM * np.eye(len(m)), Y[m])


def rank(S):
    return (S > S[np.arange(len(S)), y][:, None]).sum(1) + 1


rz, rp = rank(zs), rank(P)
for k in dict.fromkeys(kind):
    m = kind == k
    print(f"{k:4} n={m.sum():5}  zero-shot top1 {np.mean(rz[m]==1):.1%} top5 {np.mean(rz[m]<=5):.1%} | "
          f"probe top1 {np.mean(rp[m]==1):.1%} top5 {np.mean(rp[m]<=5):.1%}")
if report:
    with open(report, "w", encoding="utf-8") as f:
        for i, r in enumerate(rows):
            tz = [ids[j] for j in np.argsort(-zs[i])[:3]]
            tp = np.argsort(-P[i])[:3]
            f.write("\t".join([r[0], kind[i], str(rz[i]), str(rp[i]), f"{P[i, y[i]]:.3f}",
                               ",".join(f"{ids[j]}:{P[i, j]:.2f}" for j in tp), ",".join(tz), title[i], r[2]]) + "\n")
