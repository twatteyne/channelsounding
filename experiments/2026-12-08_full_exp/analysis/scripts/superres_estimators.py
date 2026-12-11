"""Super-resolution estimators of Wieme et al. (MUSIC, MUSIC + OWCR, MVDR), for 12_superres.py.

Verbatim copy of xiao_analyse/xiao_cs.py (outside this repository; sha256
e522cf73342f2fea56fb22732db08b1714bb1d095feac87ca2df2d010180777e), functions first_peak to
est_mvdr and the configurations MUSIC_CFG, MUSIC_OWCR_CFG, MVDR_CFG (settings taken from the
reproduction notebook of the Wieme et al. data set). channel_step and unwrapped_phase come from
cs_estimators.py (identical to xiao_cs.py). Do not edit: change the settings in 12_superres.py.
"""
import numpy as np

from cs_estimators import C0, channel_step, unwrapped_phase  # noqa: F401


def first_peak(d, p, thr):
    pk = np.where((p[1:-1] > p[:-2]) & (p[1:-1] > p[2:]) & (p[1:-1] >= thr))[0] + 1
    return d[pk[0]] if len(pk) else d[int(np.argmax(p))]


MUSIC_CFG = dict(owcr=False, sub=0.3, paths=4, dmax=12.0, det=-6.0)
MUSIC_OWCR_CFG = dict(owcr=True, sub=0.3, paths=3, dmax=8.0, det='max')
MVDR_CFG = dict(owcr=False, sub=0.3, dmax=12.0, det='max')


def array_vector(g, mask, owcr):
    ks = np.where(mask)[0]
    step = channel_step(mask)
    gg = g.copy()
    if owcr:
        k, ph = unwrapped_phase(g, mask)
        gg = np.zeros_like(g); gg[k] = np.sqrt(np.abs(g[k])) * np.exp(1j * ph / 2)
    grid = np.arange(ks[0], ks[-1] + 1, step)
    x, have = gg[grid].copy(), mask[grid]
    x[~have] = np.interp(grid[~have], grid[have], x[have].real) + 1j * np.interp(grid[~have], grid[have], x[have].imag)
    return x, step


def covariance(x, sub):
    N = len(x); L = max(int(N * sub), 6)
    X = np.array([x[j:j + L] for j in range(N - L + 1)]).T
    R = X @ X.conj().T / X.shape[1]
    J = np.eye(L)[::-1]
    return 0.5 * (R + J @ R.conj() @ J), L


def steering(L, step, dmax, owcr, d_step=0.05):
    d = np.arange(0, dmax, d_step)
    return d, np.exp(-1j * (2 if owcr else 4) * np.pi * np.outer(np.arange(L) * step * 1e6, d) / C0)


def pick(d, p_db, det):
    p_db = p_db - p_db.max()
    return d[int(np.argmax(p_db))] if det == 'max' else first_peak(d, p_db, det)


def est_music(g, mask, owcr, sub, paths, dmax, det):
    if mask.sum() < 8: return np.nan
    x, step = array_vector(g, mask, owcr)
    R, L = covariance(x, sub)
    _, V = np.linalg.eigh(R)
    d, A = steering(L, step, dmax, owcr)
    p = -10 * np.log10(np.maximum(np.sum(np.abs(V[:, :L - paths].conj().T @ A) ** 2, axis=0), 1e-12))
    return pick(d, p, det)


def est_mvdr(g, mask, owcr, sub, dmax, det):
    if mask.sum() < 8: return np.nan
    x, step = array_vector(g, mask, owcr)
    R, L = covariance(x, sub)
    Ri = np.linalg.inv(R + 1e-3 * np.trace(R).real / L * np.eye(L))
    d, A = steering(L, step, dmax, owcr)
    p = -10 * np.log10(np.maximum(np.real(np.sum(A.conj() * (Ri @ A), axis=0)), 1e-12))
    return pick(d, p, det)


