"""Did a strategy beat the market, or just ride it? And is that more than luck?"""
import numpy as np
from scipy.stats import norm


def alpha(returns, benchmark, lags=5):
    """Regress returns on the benchmark. alpha = what's left once market exposure is removed.

    The t-stat is Newey-West: honest when returns are correlated in time or vary in size.
    """
    y, x = np.asarray(returns, float), np.asarray(benchmark, float)
    X = np.column_stack([np.ones_like(x), x])
    bread = np.linalg.inv(X.T @ X)
    coef = bread @ X.T @ y
    scores = X * (y - X @ coef)[:, None]
    meat = scores.T @ scores
    for k in range(1, lags + 1):
        g = scores[k:].T @ scores[:-k]
        meat += (1 - k / (lags + 1)) * (g + g.T)
    se = np.sqrt(np.diag(bread @ meat @ bread))
    return {"alpha": coef[0], "beta": coef[1], "t": coef[0] / se[0] if se[0] > 0 else 0.0}


def bar(tries, level=0.05):
    """The t-stat needed when you've had this many tries (one-sided, Bonferroni)."""
    return norm.ppf(1 - level / tries)
