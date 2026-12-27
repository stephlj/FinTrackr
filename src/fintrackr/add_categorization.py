# CLI script to add a new categorization scheme.
#
# Copyright (c) 2026 Stephanie Johnson

import sys
import logging

from fintrackr.utils import DEFAULT_LOGGING_FORMAT
from fintrackr.categorize_data import Categorizer

if __name__ == "__main__":
    logger = logging.getLogger(__name__)

    if len(sys.argv) not in (3,4):
        raise TypeError("add_categorization takes 2 or 3 input args: (1) categorization name; (2) db username; (3) optional: IP address of the machine the db is on (default: this machine)")

    host = sys.argv[3] if len(sys.argv) == 4 else "localhost"
    logging.basicConfig(level="INFO", format=DEFAULT_LOGGING_FORMAT)
    
    with Categorizer(user=sys.argv[2], host=host) as cat:
        cat.add_categorization(categorization_name = sys.argv[1])