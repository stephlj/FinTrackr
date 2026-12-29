# CLI script to provide categories for uncategorized data.
#
# Copyright (c) 2026 Stephanie Johnson

import sys
import logging
import argparse

from fintrackr.utils import DEFAULT_LOGGING_FORMAT
from fintrackr.categorize_data import Categorizer

if __name__ == "__main__":
    logger = logging.getLogger(__name__)

    logging.basicConfig(level="INFO", format=DEFAULT_LOGGING_FORMAT)

    parser=argparse.ArgumentParser()
    parser.add_argument("--cat-scheme-name",required=True, help="name of the categorization scheme to add categories under")
    parser.add_argument("--user",required=True, help="username")
    parser.add_argument("--model", choices=['manual', 'ML', 'LLM'], help="optional, how to categorize (manual, ML, LLM)")
    parser.add_argument("--save-path", help="optional, path to save a csv for manual categorization")
    parser.add_argument("--results-path", help="optional, path to a csv of manual categorizations")
    parser.add_argument("--host", default="localhost", help="optional, machine IP running the db (default: this machine)")

    args=parser.parse_args()
    
    with Categorizer(user=args.user, host=args.host) as cat:
        cat.categorize(categorization_scheme=args.cat_scheme_name, model=args.model, out_path=args.save_path, manual_results=args.results_path)