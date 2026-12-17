"""One-command dataset setup.

    python -m backend.db.setup [--force]

1. If the nine Olist CSVs are already in ``data/raw/``, use them.
2. Otherwise download ``olistbr/brazilian-ecommerce`` with the Kaggle CLI
   (needs ``~/.kaggle/kaggle.json`` or KAGGLE_USERNAME / KAGGLE_KEY).
3. Build ``data/olist.db`` and the derived analytics tables.
"""

from __future__ import annotations

import logging
import shutil
import subprocess
import sys

from backend.core.config import settings
from backend.db.loader import DatasetError, find_csv_dir, load_all

logger = logging.getLogger(__name__)

KAGGLE_DATASET = "olistbr/brazilian-ecommerce"


def download_with_kaggle() -> None:
    exe = shutil.which("kaggle")
    if not exe:
        raise DatasetError(
            "CSV files are missing and the Kaggle CLI is not installed.\n"
            f"Either `pip install kaggle` and configure credentials, or download {KAGGLE_DATASET} "
            f"from https://www.kaggle.com/datasets/{KAGGLE_DATASET} and unzip it into {settings.raw_dir}."
        )
    settings.raw_dir.mkdir(parents=True, exist_ok=True)
    logger.info("Downloading %s with the Kaggle CLI...", KAGGLE_DATASET)
    subprocess.run([exe, "datasets", "download", KAGGLE_DATASET, "-p", str(settings.raw_dir), "--unzip"], check=True)


def main(force: bool = False) -> None:
    try:
        find_csv_dir()
    except DatasetError:
        if settings.db_path.exists() and not force:
            load_all()
            return
        download_with_kaggle()
    load_all(force=force)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        main(force="--force" in sys.argv)
    except DatasetError as e:
        logger.error(str(e))
        sys.exit(1)
