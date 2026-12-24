# CLI script to add a new category to a categorization scheme.
#
# Copyright (c) 2026 Stephanie Johnson

import sys
import logging
import argparse

from fintrackr.utils import DEFAULT_LOGGING_FORMAT
from fintrackr.fin_db import FinDB
from fintrackr.categorize import Categorizer

if __name__ == "__main__":
    logger = logging.getLogger(__name__)

    if len(sys.argv) not in (4,5,6,7):
        msg = f"""
            add_category takes 3 input args, plus 3 optional ones: 
            (1) name of categorization to add this category to; 
            (2) category name;
            (3) db username;
            (4) optional: category frequency (default: irregular);
            (5) optional: other (additional label);
            (6) optional: IP address of the machine the db is on (default: this machine)
        """
        raise TypeError(msg)

    logging.basicConfig(level="INFO", format=DEFAULT_LOGGING_FORMAT)

    parser=argparse.ArgumentParser()
    parser.add_argument("--cat_scheme_name", help="name of the categorization scheme that this category belongs to")
    parser.add_argument("--category_name", help="name of category to add")
    parser.add_argument("--user", help="username")
    parser.add_argument("--freq", help="optional, frequncy at which transactions in this category recur (default: 'irregular')")
    parser.add_argument("--other", help="optional, additional tag for this category (default: null)")
    parser.add_argument("--host", default="localhost", help="optional, machine IP running the db (default: this machine)")

    args=parser.parse_args()
    
    with Categorizer(user=args.user, host=args.host) as cat:
        cat.add_category(categorization_name = args.cat_scheme_name, label=args.category_name, frequency=args.freq, other=args.other)