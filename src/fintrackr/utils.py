"""
Small utilities used by multiple modules.

Copyright (c) 2026 Stephanie Johnson
"""

import os
import csv

DEFAULT_LOGGING_FORMAT = (
    "%(levelname)s %(asctime)-15s @ %(module)s.%(funcName)s.%(lineno)d - %(msg)s"
)

CONFIG_PATH = os.path.join(os.path.dirname(__file__),"config.yml")
SCHEMA_PATH = os.path.join(os.path.dirname(__file__),"schema.sql")

date_format = "%m/%d/%Y"

def read_rows(path: str)->list[list[str]]:
    # Helper for reading csvs. Assumes no header (ie doesn't special case the first row)
    # TODO see nice to haves in review - add encoding and so forth
    with open(path, mode='r') as f:
        # Strip spaces around entries on load (particularly important if there's a header row)
        return [[cell.strip() for cell in row] for row in csv.reader(f)]

def write_header_csv(path: str, header: list[str], rows: list[dict]) -> None:
    with open(path, 'w', newline='') as newf:
        writer=csv.DictWriter(newf, fieldnames=header)
        writer.writeheader()
        for r in rows:
            writer.writerow(r)