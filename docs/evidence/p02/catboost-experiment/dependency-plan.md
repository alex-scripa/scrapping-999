# P-02 CatBoost dependency closure

Status: **PREPARED AND VERIFIED FOR SYNTHETIC USE ONLY.** Target is the existing CPython 3.14.7 x64 Windows 11 host. CatBoost 1.2.10 and NumPy 2.5.4 have official CPython 3.14 Windows x64 wheels. The exact CatBoost wheel is 101.7 MB with PyPI SHA-256 `951c5bdf27b8edb6ca624f41134888c666ae68275488803d3c91ce83e154f0c5`; the NumPy wheel is 12.7 MB with SHA-256 `2ca144f15135b6212a5c47b1e2aeca6e412f102f95a2d5d88d8aec77eb255de3`. Published metadata and compatibility are linked from the [CatBoost PyPI release](https://pypi.org/project/catboost/1.2.10/), [NumPy PyPI release](https://pypi.org/project/numpy/2.5.4/), and [official CatBoost install documentation](https://catboost.ai/docs/en/concepts/python-installation).

CatBoost wheel metadata requires the visualization packages too, even though the runner does not plot. The complete resolver-selected runtime closure contains 18 exact binary wheels. Every local wheel digest was compared with its matching PyPI JSON release record; no sdist or source build was used. The full immutable set is in `wheelhouse-manifest.json`, exact pip hash pins are in `requirements.lock`, and wheel files are retained under `wheelhouse/` (193,287,542 bytes total).

## Offline isolated install

From the repository root, recreate an isolated venv and install only from the local, hash-verified wheelhouse:

```powershell
D:/Miniconda3/python.exe -B -m venv --without-pip .tmp-p02-catboost-venv
D:/Miniconda3/python.exe -B -m pip --python .tmp-p02-catboost-venv/Scripts/python.exe install --no-index --find-links docs/evidence/p02/catboost-experiment/wheelhouse --require-hashes -r docs/evidence/p02/catboost-experiment/requirements.lock
D:/Miniconda3/python.exe -B -m pip --python .tmp-p02-catboost-venv/Scripts/python.exe check
.tmp-p02-catboost-venv/Scripts/python.exe -c "import catboost,numpy; print(catboost.__version__,numpy.__version__)"
```

This uses workspace pip to target only the disposable venv. It does not install into the host interpreter. Verified result: all 18 pinned wheels installed, `pip check` reports no broken requirements, imports report CatBoost `1.2.10` and NumPy `2.5.4`. The environment was used only for the synthetic smoke and leakage/support tests; no real rows were loaded.

The wheelhouse contains: catboost 1.2.10, contourpy 1.4.0, cycler 0.12.1, fonttools 4.68.0, graphviz 0.21, kiwisolver 1.5.1, matplotlib 3.11.2, narwhals 2.28.0, numpy 2.5.4, packaging 26.3, pandas 3.1.1, pillow 13.0.0, plotly 7.1.0, pyparsing 3.3.3, python-dateutil 4.0.0, scipy 1.18.1, six 1.17.0, and tzdata 2026.6. All exact filenames, tags, SHA-256 values and PyPI URLs are in the manifest.

Installation/download/build is not part of the real-data train command. Real R8 training requires a fresh grant pinned to the reviewed plan, export, key fingerprint, reviewer artifact and unchanged resource limits. No global install, network install, source build or final holdout is permitted by this package.
