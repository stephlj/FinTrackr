# Tests that don't require a db connection (see test_db_integrations for those)

import unittest

import fintrackr.display_budget as budget

class TestDisplayBudget(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.expenses=[]

    def test_calc_monthly_avgs():
        pass

    def test_display_report():
        pass