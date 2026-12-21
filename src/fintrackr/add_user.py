# Add a new user to the db.
#
# Copyright (c) 2026 Stephanie Johnson

import sys, getpass
import logging

from dbcommons.add_user import add_user

from fintrackr.utils import DEFAULT_LOGGING_FORMAT, CONFIG_PATH

def add_fin_user(name: str, pw: str, admin_pw: str, path_to_config: str=CONFIG_PATH)->None:
    add_user(name=name, pw=pw, admin_pw=admin_pw, path_to_config=path_to_config)

if __name__ == "__main__":
    logger = logging.getLogger(__name__)

    if len(sys.argv) != 2:
        raise ValueError("add_user takes 1 arg: new user name")
    
    logging.basicConfig(level="INFO", format=DEFAULT_LOGGING_FORMAT)

    new_user_name = sys.argv[1]
    new_user_pw = getpass.getpass(f"Choose a password for {new_user_name}: ")
    if getpass.getpass("Type it again to confirm: ") != new_user_pw:
        sys.exit("Passwords didn't match; aborting add_user")
    admin_pw = getpass.getpass("FinTrackr admin password: ")

    add_fin_user(name=new_user_name, pw=new_user_pw, admin_pw=admin_pw)

    logger.info(f"Added new user with username {new_user_name}")