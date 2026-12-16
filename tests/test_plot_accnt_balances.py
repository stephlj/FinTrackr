# test_plot_accnt_balances.py
#
# Copyright (c) 2025, 2026 Stephanie Johnson

import unittest
import matplotlib.pyplot as plt

from datetime import date
from decimal import Decimal

import fintrackr.plot_accnt_balances as plot
from fintrackr.fin_dataclasses import Transaction, Balance

class TestPlotAccntBalances(unittest.TestCase):
    # The main function in plot_accnt_balances doesn't have testing coverage because it requires db access

    @classmethod
    def setUpClass(cls):
        cls.bals = [Balance(balance_date=date(year=2025,month=7,day=5),amount=Decimal('5000.00')), # end of day!
                 Balance(balance_date=date(year=2025,month=9,day=1),amount=Decimal('2250.02'))
                 ]

        cls.trans = [Transaction(posted_date=date(year=2025, month=7, day=5),amount=Decimal('-200.50'), description="Desc0"),
                 Transaction(posted_date=date(year=2025,month=8,day=1), amount=Decimal('-250.00'), description="Desc1"),
                 Transaction(posted_date=date(year=2025,month=8,day=10), amount=Decimal('50.00'), description="Desc2"),
                 Transaction(posted_date=date(year=2025,month=8,day=15), amount=Decimal('-2050.98'), description="Desc3"),
                 Transaction(posted_date=date(year=2025,month=8,day=20), amount=Decimal('-499.00'), description="Desc4"),
                 Transaction(posted_date=date(year=2025,month=9,day=10), amount=Decimal('-250.00'), description="Desc5"),
                 Transaction(posted_date=date(year=2025,month=10,day=10), amount=Decimal('-500.00'), description="Desc6")
                 ]

        # This is one of the examples in test_relative_bal_by_date
        cls.calc_bals = [Transaction(posted_date=date(year=2025, month=7, day=5), amount=Decimal(str(2250.02+200.50+250.00-50.00+2050.98+499.00)), description="Initial balance"),
                                    Transaction(posted_date=date(year=2025, month=7, day=5), amount=Decimal(str(2250.02+250.00-50.00+2050.98+499.00)), description="Desc0"),
                                    Transaction(posted_date=date(year=2025,month=8,day=1), amount=Decimal(str(2250.02-50.00+2050.98+499.00)), description="Desc1"),
                                    Transaction(posted_date=date(year=2025,month=8,day=10), amount=Decimal(str(2250.02+2050.98+499.00)), description="Desc2"),
                                    Transaction(posted_date=date(year=2025,month=8,day=15), amount=Decimal(str(2250.02+499.00)), description="Desc3"),
                                    Transaction(posted_date=date(year=2025,month=8,day=20), amount=Decimal(str(2250.02)), description="Desc4"),
                                    Transaction(posted_date=date(year=2025, month=9, day=1), amount=Decimal('2250.02'), description="Reference"),
                                    Transaction(posted_date=date(year=2025,month=9,day=10), amount=Decimal(str(2250.02-250.00)), description="Desc5"),
                                    Transaction(posted_date=date(year=2025,month=10,day=10), amount=Decimal(str(2250.02-250.00-500.00)), description="Desc6")
                                ]

    def test_relative_bal_by_date(self):
        # Check relative to zero (which will be earlist transaction date, but EOD)
        rel_bals_1 = plot.relative_bal_by_date(references=[], transactions=self.trans)
        self.assertEqual(rel_bals_1, 
                        [Transaction(posted_date=date(year=2025, month=7, day=5), amount=Decimal('200.50'), description="Initial balance"),
                            Transaction(posted_date=date(year=2025, month=7, day=5), amount=Decimal('0.00'), description="Desc0"), # Change after first transaction
                            Transaction(posted_date=date(year=2025, month=7, day=5), amount=Decimal('0.00'), description="Reference"), # EOD first transaction date is zero
                            Transaction(posted_date=date(year=2025,month=8,day=1), amount=Decimal('-250.00'), description="Desc1"),
                            Transaction(posted_date=date(year=2025,month=8,day=10), amount=Decimal(str(-250.00+50.00)), description="Desc2"),
                            Transaction(posted_date=date(year=2025,month=8,day=15), amount=Decimal(str(-250.00+50.00-2050.98)), description="Desc3"),
                            Transaction(posted_date=date(year=2025,month=8,day=20), amount=Decimal(str(-250.00+50.00-2050.98-499.00)), description="Desc4"),
                            Transaction(posted_date=date(year=2025,month=9,day=10), amount=Decimal(str(-250.00+50.00-2050.98-499.00-250.00)), description="Desc5"),
                            Transaction(posted_date=date(year=2025,month=10,day=10), amount=Decimal(str(-250.00+50.00-2050.98-499.00-250.00-500.00)), description="Desc6")
                            ]
                         )
        
        # Check relative to a single date in the middle, between transaction posted dates
        rel_bals_2 = plot.relative_bal_by_date(references = [self.bals[-1]], transactions = self.trans)
        self.assertEqual(rel_bals_2, 
                        [Transaction(posted_date=date(year=2025, month=7, day=5), amount=Decimal(str(2250.02+200.50+250.00-50.00+2050.98+499.00)), description="Initial balance"),
                            Transaction(posted_date=date(year=2025, month=7, day=5), amount=Decimal(str(2250.02+250.00-50.00+2050.98+499.00)), description="Desc0"),
                            Transaction(posted_date=date(year=2025,month=8,day=1), amount=Decimal(str(2250.02-50.00+2050.98+499.00)), description="Desc1"),
                            Transaction(posted_date=date(year=2025,month=8,day=10), amount=Decimal(str(2250.02+2050.98+499.00)), description="Desc2"),
                            Transaction(posted_date=date(year=2025,month=8,day=15), amount=Decimal(str(2250.02+499.00)), description="Desc3"),
                            Transaction(posted_date=date(year=2025,month=8,day=20), amount=Decimal(str(2250.02)), description="Desc4"),
                            Transaction(posted_date=date(year=2025, month=9, day=1), amount=Decimal('2250.02'), description="Reference"),
                            Transaction(posted_date=date(year=2025,month=9,day=10), amount=Decimal(str(2250.02-250.00)), description="Desc5"),
                            Transaction(posted_date=date(year=2025,month=10,day=10), amount=Decimal(str(2250.02-250.00-500.00)), description="Desc6")
                            ]
                         )

        # Check relative to a single date at one end, same as a posted date
        rel_bals_3 = plot.relative_bal_by_date(references=[self.bals[0]], transactions=self.trans)
        self.assertEqual(rel_bals_3, 
                        [Transaction(posted_date=date(year=2025, month=7, day=5), amount=Decimal(str(5000.00+200.50)), description="Initial balance"),
                            Transaction(posted_date=date(year=2025, month=7, day=5), amount=Decimal('5000.00'), description="Desc0"), # Change after first transaction
                            Transaction(posted_date=date(year=2025, month=7, day=5), amount=Decimal('5000.00'), description="Reference"), # EOD first transaction date is zero
                            Transaction(posted_date=date(year=2025,month=8,day=1), amount=Decimal(str(5000.00-250.00)), description="Desc1"),
                            Transaction(posted_date=date(year=2025,month=8,day=10), amount=Decimal(str(5000.00-250.00+50.00)), description="Desc2"),
                            Transaction(posted_date=date(year=2025,month=8,day=15), amount=Decimal(str(5000.00-250.00+50.00-2050.98)), description="Desc3"),
                            Transaction(posted_date=date(year=2025,month=8,day=20), amount=Decimal(str(5000.00-250.00+50.00-2050.98-499.00)), description="Desc4"),
                            Transaction(posted_date=date(year=2025,month=9,day=10), amount=Decimal(str(5000.00-250.00+50.00-2050.98-499.00-250.00)), description="Desc5"),
                            Transaction(posted_date=date(year=2025,month=10,day=10), amount=Decimal(str(5000.00-250.00+50.00-2050.98-499.00-250.00-500.00)), description="Desc6")
                            ]
                         )
        
        # Check relative to a single date later than the latest transaction
        rel_bals_4 = plot.relative_bal_by_date(references=[Balance(balance_date=date(year=2026,month=1,day=1), amount=Decimal('1750.02'))], transactions=self.trans)
        self.assertEqual(rel_bals_4, 
                        [Transaction(posted_date=date(year=2025, month=7, day=5), amount=Decimal(str(1750.02+500.00+250.00+499.00+2050.98-50.00+250.00+200.50)), description="Initial balance"),
                            Transaction(posted_date=date(year=2025, month=7, day=5), amount=Decimal(str(1750.02+500.00+250.00+499.00+2050.98-50.00+250.00)), description="Desc0"),
                            Transaction(posted_date=date(year=2025,month=8,day=1), amount=Decimal(str(1750.02+500.00+250.00+499.00+2050.98-50.00)), description="Desc1"),
                            Transaction(posted_date=date(year=2025,month=8,day=10), amount=Decimal(str(1750.02+500.00+250.00+499.00+2050.98)), description="Desc2"),
                            Transaction(posted_date=date(year=2025,month=8,day=15), amount=Decimal(str(1750.02+500.00+250.00+499.00)), description="Desc3"),
                            Transaction(posted_date=date(year=2025,month=8,day=20), amount=Decimal(str(1750.02+500.00+250.00)), description="Desc4"),
                            Transaction(posted_date=date(year=2025,month=9,day=10), amount=Decimal(str(1750.02+500.00)), description="Desc5"),
                            Transaction(posted_date=date(year=2025,month=10,day=10), amount=Decimal(str(1750.02)), description="Desc6"),
                            Transaction(posted_date=date(year=2026,month=1,day=1), amount=Decimal('1750.02'), description="Reference")
                            ]
                         )
        
        # Check relative to a single date at other end, same as a posted date
        rel_bals_5 = plot.relative_bal_by_date(references=[Balance(balance_date=date(year=2025,month=10,day=10), amount=Decimal('1750.02'))], transactions=self.trans)
        self.assertEqual(rel_bals_5, 
                        [Transaction(posted_date=date(year=2025, month=7, day=5), amount=Decimal(str(1750.02+500.00+250.00+499.00+2050.98-50.00+250.00+200.50)), description="Initial balance"),
                            Transaction(posted_date=date(year=2025, month=7, day=5), amount=Decimal(str(1750.02+500.00+250.00+499.00+2050.98-50.00+250.00)), description="Desc0"),
                            Transaction(posted_date=date(year=2025,month=8,day=1), amount=Decimal(str(1750.02+500.00+250.00+499.00+2050.98-50.00)), description="Desc1"),
                            Transaction(posted_date=date(year=2025,month=8,day=10), amount=Decimal(str(1750.02+500.00+250.00+499.00+2050.98)), description="Desc2"),
                            Transaction(posted_date=date(year=2025,month=8,day=15), amount=Decimal(str(1750.02+500.00+250.00+499.00)), description="Desc3"),
                            Transaction(posted_date=date(year=2025,month=8,day=20), amount=Decimal(str(1750.02+500.00+250.00)), description="Desc4"),
                            Transaction(posted_date=date(year=2025,month=9,day=10), amount=Decimal(str(1750.02+500.00)), description="Desc5"),
                            Transaction(posted_date=date(year=2025,month=10,day=10), amount=Decimal(str(1750.02)), description="Desc6"),
                            Transaction(posted_date=date(year=2025,month=10,day=10), amount=Decimal('1750.02'), description="Reference")
                            ]
                         )
        
        # Check relative to a single date earlier than the earliest transaction
        rel_bals_6 = plot.relative_bal_by_date(references=[Balance(balance_date=date(year=2025, month=7, day=1),amount=Decimal(str(5000.00+200.50)))], transactions=self.trans)
        self.assertEqual(rel_bals_6, 
                        [Transaction(posted_date=date(year=2025, month=7, day=1), amount=Decimal(str(5000.00+200.50)), description="Reference"), 
                            Transaction(posted_date=date(year=2025, month=7, day=5), amount=Decimal(str(5000.00+200.50)), description="Initial balance"),
                            Transaction(posted_date=date(year=2025, month=7, day=5), amount=Decimal(str('5000.00')), description="Desc0"),
                            Transaction(posted_date=date(year=2025,month=8,day=1), amount=Decimal(str(5000.00-250.00)), description="Desc1"),
                            Transaction(posted_date=date(year=2025,month=8,day=10), amount=Decimal(str(5000.00-250.00+50.00)), description="Desc2"),
                            Transaction(posted_date=date(year=2025,month=8,day=15), amount=Decimal(str(5000.00-250.00+50.00-2050.98)), description="Desc3"),
                            Transaction(posted_date=date(year=2025,month=8,day=20), amount=Decimal(str(5000.00-250.00+50.00-2050.98-499.00)), description="Desc4"),
                            Transaction(posted_date=date(year=2025,month=9,day=10), amount=Decimal(str(5000.00-250.00+50.00-2050.98-499.00-250.00)), description="Desc5"),
                            Transaction(posted_date=date(year=2025,month=10,day=10), amount=Decimal(str(5000.00-250.00+50.00-2050.98-499.00-250.00-500.00)), description="Desc6")
                            ]
                         )

        # Check relative to the most recent date in a list
        rel_bals_7 = plot.relative_bal_by_date(references=self.bals,transactions=self.trans)
        self.assertEqual(rel_bals_7, 
                        [Transaction(posted_date=date(year=2025, month=7, day=5), amount=Decimal(str(2250.02+200.50+250.00-50.00+2050.98+499.00)), description="Initial balance"),
                            Transaction(posted_date=date(year=2025, month=7, day=5), amount=Decimal(str(2250.02+250.00-50.00+2050.98+499.00)), description="Desc0"),
                            Transaction(posted_date=date(year=2025,month=8,day=1), amount=Decimal(str(2250.02-50.00+2050.98+499.00)), description="Desc1"),
                            Transaction(posted_date=date(year=2025,month=8,day=10), amount=Decimal(str(2250.02+2050.98+499.00)), description="Desc2"),
                            Transaction(posted_date=date(year=2025,month=8,day=15), amount=Decimal(str(2250.02+499.00)), description="Desc3"),
                            Transaction(posted_date=date(year=2025,month=8,day=20), amount=Decimal(str(2250.02)), description="Desc4"),
                            Transaction(posted_date=date(year=2025, month=9, day=1), amount=Decimal('2250.02'), description="Reference"),
                            Transaction(posted_date=date(year=2025,month=9,day=10), amount=Decimal(str(2250.02-250.00)), description="Desc5"),
                            Transaction(posted_date=date(year=2025,month=10,day=10), amount=Decimal(str(2250.02-250.00-500.00)), description="Desc6")
                            ]
                         )
        
        # What happens if there are no transactions or balances in the date range?
        rel_bals_8 = plot.relative_bal_by_date(references=[], transactions=[])
        self.assertEqual(rel_bals_8, [])

    def test_plot_balances(self):
        # Just a smoke test (does it run)
        plot.plot_balances(all_balances=self.bals, calculated_balances=self.calc_bals, block_bool=False)

        plt.close('all') # may not need this, may get handled by pytest/unittest

        # Does it handle the no-balances case
        plot.plot_balances(all_balances=[],calculated_balances=self.calc_bals, block_bool=False)
        plt.close('all')

    