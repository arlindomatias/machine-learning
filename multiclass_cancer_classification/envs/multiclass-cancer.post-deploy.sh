#!/usr/bin/env bash
# conda list --explicit cannot record pip packages, so the pin file installs only the
# conda half of this environment. Snakemake runs this script right after creating it.
set -euo pipefail

python -m pip install --no-cache-dir keras==3.16.0 tensorflow==2.22.1
python -c "import tensorflow as tf; assert tf.__version__ == '2.22.1', tf.__version__"
