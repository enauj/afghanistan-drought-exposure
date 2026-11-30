# Afghanistan drought exposure

Drought hazard indicator (SPEI-6 event-month share) per ADM2 district for the HeiGIT Afghanistan risk assessment. Method notes are in [documentation/research/](documentation/research/).

## Setup

Requires Python 3.13. Create a virtual environment **outside** any cloud-synced folder (e.g. iCloud), then install the pinned dependencies:

```powershell
py -3.13 -m venv C:\Users\<you>\.venvs\afg-drought
C:\Users\<you>\.venvs\afg-drought\Scripts\Activate.ps1
pip install -r requirements.txt
```

- `requirements.txt`: direct dependencies, pinned.
- `requirements-lock.txt`: full environment from `pip freeze`, for an exact rebuild (`pip install -r requirements-lock.txt`).

## Data

Input data is not tracked in git. See [data/README.md](data/README.md).

## Structure

```
data/           input data (git-ignored)
scripts/        processing scripts
results/        outputs
documentation/  method notes and research
```
