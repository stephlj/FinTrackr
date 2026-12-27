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

    if len(sys.argv) not in (3,4,5,6,7):
        msg = f"""
            add_category takes 2 input args, plus 3 optional ones: 
            (1) name of categorization to add categories to transactions for; 
            (2) db username;
            (3) optional: how to categorize (manual, ML, LLM) - no need to pass if passing a path to manual categorizations
            (4) optional: path to save a csv for manual categorization;
            (5) optional: path to completed manual categorizations;
            (6) optional: IP address of the machine the db is on (default: this machine)
        """
        raise TypeError(msg)

    logging.basicConfig(level="INFO", format=DEFAULT_LOGGING_FORMAT)

    parser=argparse.ArgumentParser()
    parser.add_argument("--cat_scheme_name", help="name of the categorization scheme to add categories under")
    parser.add_argument("--user", help="username")
    parser.add_argument("--model", help="optional, how to categorize (manual, ML, LLM)")
    parser.add_argument("--save_path", help="optional, path to save a csv for manual categorization")
    parser.add_argument("--results_path", help="optional, path to a csv of manual categorizations")
    parser.add_argument("--host", default="localhost", help="optional, machine IP running the db (default: this machine)")

    args=parser.parse_args()
    
    with Categorizer(user=args.user, host=args.host) as cat:
        cat.categorize(categorization_scheme=args.cat_scheme_name, model=args.model, out_path=args.save_path, manual_results=args.results_path)