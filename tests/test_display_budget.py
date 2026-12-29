# Tests that don't require a db connection (see test_db_integrations for those)

import unittest

import fintrackr.display_budget

class TestPlotAccntBalances(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.expenses=[]

    def test_calc_monthly_avgs():
        # This might end up needing a db connection ...
        pass

    def test_display_report():
        pass