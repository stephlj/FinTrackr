# Output a summary of expenses in a time period
#
# Copyright (c) 2026 Stephanie Johnson

import argparse
import datetime
import yaml
import logging

from fintrackr.fin_db import FinDB
from fintrackr.fin_dataclasses import Transaction
from fintrackr.utils import CONFIG_PATH, date_format, DEFAULT_LOGGING_FORMAT

logger = logging.getLogger(__name__)

def get_categorized_expenses(cat_name: str, 
                             date_range: list[datetime.date], 
                             username: str, 
                             pw: str | None=None, 
                             db_config: str = '', 
                             host: str = "localhost") -> list[Transaction]| None:
    
    if db_config=='':
        db_config = CONFIG_PATH
    
    with open(db_config, "r") as config_file:
        config = yaml.safe_load(config_file)
        db_name = config["db"]["db_name"]

    with FinDB(user=username, pw=pw, db_name=db_name, host=host) as dbconn:
        all_accnts = dbconn.get_all_data_sources()
        total_trans = 0
        for a in all_accnts:
            total_trans += len(dbconn.get_transactions_in_date_range(accnt_name=a, date_range=date_range))
        if total_trans>0:
            expenses = dbconn.get_categorized(categorization=cat_name, date_range = date_range)
    if total_trans==0:
        logger.info(f"No transactions logged in date range {date_range[0]} to {date_range[1]}")
        return None
    elif len(expenses)==0:
        logger.info(f"No transactions are categorized in date range {date_range[0]} to {date_range[1]}")
        return None
    else:
        logger.info(f"Calculating montly budget based on {len(expenses)} transactions that are categorized, out of {total_trans} in this date range")
        return expenses

def calc_monthly_avgs(expenses: list[Transaction]):
    pass

def display_report():
    pass

if __name__ == "__main__":
    logging.basicConfig(level="INFO", format=DEFAULT_LOGGING_FORMAT)

    parser=argparse.ArgumentParser()
    parser.add_argument("--user",required=True, help="username")
    parser.add_argument("--categorization",required=True, help="name of the categorization scheme to use")
    parser.add_argument("--start-date",required=True, help="how far back to calculate monthly averages from")
    parser.add_argument("--end-date", default=datetime.date.today(), help="optional, if not provided monthly averages will be calculated up to today")
    parser.add_argument("--host", default="localhost", help="optional, machine IP running the db (default: this machine)")

    args=parser.parse_args()

    expenses = get_categorized_expenses(cat_name=args.categorization, 
                                        date_range=[datetime.datetime.strptime(args.start_date, date_format).date(), 
                                                                datetime.datetime.strptime(args.end_date, date_format).date()],
                                        username=args.user,
                                        pw=args.pw,
                                        host=args.host)
    
    if expenses is not None:
        avgs = calc_monthly_avgs(expenses)
        
        display_report(avgs)