import numpy as np
from sklearn.linear_model import SGDClassifier
from sklearn.metrics import log_loss

rng = np.random.default_rng(0)
n, d = 400, 20
X = rng.standard_normal((n, d))
w = rng.standard_normal(d)
y = (X @ w + 0.3 * rng.standard_normal(n) > 0).astype(int)

clf = SGDClassifier(loss="log_loss", learning_rate="constant", eta0=0.1,
                    alpha=1e-4, average=False, random_state=0)
classes = np.array([0, 1])
losses = []
for t in range(1, 31):
    lr = 0.1 * t / 10.0  # pretend warmup then constant
    clf.eta0 = lr
    clf.partial_fit(X, y, classes=classes)
    losses.append(log_loss(y, clf.predict_proba(X)[:, 1]))
print("eta0 now:", clf.eta0)
print("first 3 losses:", [round(v, 4) for v in losses[:3]])
print("last 3 losses:", [round(v, 4) for v in losses[-3:]])
print("loss decreasing:", losses[-1] < losses[0])
print("coef_ shape:", clf.coef_.shape, "intercept:", clf.intercept_.shape)
print("predict_proba shape:", clf.predict_proba(X).shape)
print("row sums (first 3):", clf.predict_proba(X)[:3].sum(axis=1))
