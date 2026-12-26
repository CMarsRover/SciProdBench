import json, numpy as np, os

base = "/app/data/torchvision/references/seti_mls"
with np.load(os.path.join(base, "data/visible_dev.npz")) as d:
    for k in d.files:
        a = d[k]
        fin = bool(np.isfinite(a).all()) if np.issubdtype(a.dtype, np.floating) else "n/a(int)"
        print(f"npz key={k!r} shape={a.shape} dtype={a.dtype} finite={fin}")
    X = d["X_train"]; y = d["y_train"]; Xt = d["X_test"]; yt = d["y_test"]
    print("y_train unique", np.unique(y), "counts", np.bincount(y.astype(int)))
    print("y_train mean(pos)=", float(y.mean()))
    print("y_test  unique", np.unique(yt), "counts", np.bincount(yt.astype(int)))
    print("y_test  mean(pos)=", float(yt.mean()))
    print("X_train min/max/mean_abs/std:", float(X.min()), float(X.max()), float(np.abs(X).mean()), float(X.std()))
    print("X_test shape", Xt.shape, "min/max", float(Xt.min()), float(Xt.max()))

print("\n---- dataset_card.json ----")
print(open(os.path.join(base, "dataset_card.json")).read())

print("\n---- subset_manifest.csv head ----")
with open(os.path.join(base, "subset_manifest.csv")) as f:
    for i, line in enumerate(f):
        if i < 6:
            print(line.rstrip())
        else:
            break
nlines = sum(1 for _ in open(os.path.join(base, "subset_manifest.csv")))
print("manifest total lines:", nlines)

print("\n---- scaffold facts ----")
src = open(os.path.join(base, "custom_batch_policy.py")).read().split("\n")
print("total lines:", len(src))
for idx in (19, 20, 110, 111, 149):
    print(f"line {idx+1}:", repr(src[idx]))
