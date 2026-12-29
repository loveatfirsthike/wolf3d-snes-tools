"""A picture as tiles of 15 colours, each tile with one of eight palettes: 120 colours in half the space of 256."""
import numpy as np

GREY = (.3, .59, .11)


def snes(a):
    return np.round(a / 255 * 31) * 255 / 31


def groups(p, n, k, rounds, c=None):
    """k-means; p: points, n: how often. -> centres"""
    if c is None:
        c = [p[np.argmax(n)]]
        d = ((p - c[0]) ** 2).sum(1)
        while len(c) < k:
            c.append(p[np.argmax(d * n ** .5)])
            d = np.minimum(d, ((p - c[-1]) ** 2).sum(1))
        c = np.array(c)
    for _ in range(rounds):
        a = ((p[:, None] - c[None]) ** 2).sum(2).argmin(1)
        m = np.bincount(a, n, k)
        s = np.stack([np.bincount(a, n * p[:, j], k) for j in range(p.shape[1])], 1)
        c = np.where(m[:, None] > 0, s / np.maximum(m, 1e-9)[:, None], c)
    return c


def fit(rows, pals=8, cols=15, rounds=12):
    """rows of (r, g, b) -> (palettes, darkest colour first; palette of each tile; its 64 colour numbers, from 0)"""
    a = np.array(rows, float)
    h, w = a.shape[:2]
    t = a.reshape(h // 8, 8, w // 8, 8, 3).transpose(0, 2, 1, 3, 4).reshape(-1, 64, 3)
    look = np.concatenate([t.mean(1), t.std(1) * .7, np.quantile(t, .1, 1) * .5, np.quantile(t, .9, 1) * .5], 1)
    g = groups(look, np.ones(len(look)), pals, 20)
    own = ((look[:, None] - g[None]) ** 2).sum(2).argmin(1)
    p = [np.zeros((cols, 3))] * pals
    for r in range(rounds):
        for k in range(pals):
            m = t[own == k].reshape(-1, 3)
            if len(m):
                u, at = np.unique(np.round(m / 4) * 4, axis=0, return_inverse=True)
                p[k] = groups(u, np.bincount(at.ravel()).astype(float), cols, 6, None if r < 3 else p[k])
        cost = np.stack([((t[:, :, None] - snes(q)[None, None]) ** 2).sum(3).min(2).sum(1) for q in p], 1)
        new = cost.argmin(1)
        if r > 3 and (new == own).all():
            break
        own = new
    p = [snes(q)[np.argsort(q @ GREY, kind='stable')] for q in p]
    px = np.stack([((x[:, None] - p[k][None]) ** 2).sum(2).argmin(1) for x, k in zip(t, own)])
    return [[tuple(int(round(v)) for v in c) for c in q] for q in p], own.tolist(), px.tolist()
