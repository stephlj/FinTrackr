# One-time initialization of the database.
#
# Copyright (c) 2026 Stephanie Johnson

import sys, getpass
import logging

from dbcommons.init_db import init_db

from fintrackr.utils import DEFAULT_LOGGING_FORMAT, CONFIG_PATH, SCHEMA_PATH

def fin_init(admin_pw: str, path_to_config: str=CONFIG_PATH)->None:
    init_db(pw=admin_pw,path_to_config=path_to_config, path_to_schema=SCHEMA_PATH)

if __name__ == "__main__":
    logger = logging.getLogger(__name__)

    if len(sys.argv) != 1:
        raise ValueError("fin_init takes no args")
    
    logging.basicConfig(level="INFO", format=DEFAULT_LOGGING_FORMAT)

    admin_pw = getpass.getpass("Choose a password for the FinTrackr admin account: ")
    if getpass.getpass("Type it again to confirm: ") != admin_pw:
        sys.exit("Passwords didn't match; aborting initialization")
    
    fin_init(admin_pw=admin_pw)