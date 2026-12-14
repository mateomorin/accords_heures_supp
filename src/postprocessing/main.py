"""Run the overtime premium post-processing, locally or with an S3 export."""

import argparse
import logging
import sys

import config
from process_majorations import describe, process_year

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(description="Post-process overtime premium mentions.")
    parser.add_argument(
        "--years",
        type=int,
        nargs="+",
        default=list(config.DEFAULT_YEARS),
        help="Years to process.",
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="Export the treated years to S3 instead of only printing statistics.",
    )
    return parser.parse_args()


def output_path(year: int) -> str:
    """Build the treated dataset path for one year."""
    return f"{config.TREATED_DIR}/year={year}/majorations.parquet"


def main() -> None:
    """Process the requested years."""
    args = parse_args()
    failed = []
    for year in args.years:
        logger.info("=== YEAR %d ===", year)
        try:
            df = process_year(year, write_llm_cache=args.write)
        except Exception as e:
            logger.error("Year %d failed: %r", year, e)
            failed.append(year)
            continue
        logger.info("\n%s", describe(df))
        if args.write:
            path = output_path(year)
            df.to_parquet(path, filesystem=config.fs)
            logger.info("Wrote %d rows to %s", len(df), path)
        else:
            logger.info("No export: run again with --write to store year %d on S3.", year)
    if failed:
        logger.error("%d year(s) failed: %s — no export for them.", len(failed), failed)
        sys.exit(1)


if __name__ == "__main__":
    main()
