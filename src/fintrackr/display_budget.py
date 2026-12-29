# Output a summary of expenses in a time period
#
# Copyright (c) 2026 Stephanie Johnson

import argparse
import datetime
import yaml

from fintrackr.fin_db import FinDB
from fintrackr.utils import CONFIG_PATH, date_format

def calc_monthly_avgs():
    pass

def display_report():
    pass

if __name__ == "__main__":

    parser=argparse.ArgumentParser()
    parser.add_argument("--user",required=True, help="username")
    parser.add_argument("--categorization",required=True, help="name of the categorization scheme to use")
    parser.add_argument("--start-date",required=True, help="how far back to calculate monthly averages from")
    parser.add_argument("--end-date", default=datetime.date.today(), help="optional, if not provided monthly averages will be calculated up to today")
    parser.add_argument("--host", default="localhost", help="optional, machine IP running the db (default: this machine)")

    args=parser.parse_args()

    with open(CONFIG_PATH, "r") as config_file:
        config = yaml.safe_load(config_file)
        db_name = config["db"]["db_name"]

    with FinDB(user=args.user,db_name=db_name, host=args.host) as dbconn:
        expenses = dbconn.get_categorized(cat_scheme=args.categorization,
                                            date_range = [datetime.datetime.strptime(args.start_date, date_format).date(), 
                                                            datetime.datetime.strptime(args.end_date, date_format).date()])

    avgs = calc_monthly_avgs()
    
    display_report(avgs)