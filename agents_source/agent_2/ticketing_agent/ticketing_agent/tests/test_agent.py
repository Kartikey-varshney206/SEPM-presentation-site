import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ticketing_agent import TicketingAgent, TicketingError


class TicketingAgentTests(unittest.TestCase):
    def setUp(self):
        self.agent = TicketingAgent()

    def test_search(self):
        self.assertEqual(len(self.agent.search_routes("central", "airport")), 2)
        self.assertEqual(self.agent.search_routes("x", "y"), [])

    def test_quote_discounts(self):
        self.assertEqual(self.agent.quote("R100", 2, "student"), 80.0)
        self.assertEqual(self.agent.quote("R100", 1, "senior"), 48.0)

    def test_book_and_capacity(self):
        self.agent.book("R200", "Asha", 3)
        self.assertEqual(self.agent.seats_available("R200"), 0)
        with self.assertRaises(TicketingError):
            self.agent.book("R200", "Ben", 1)

    def test_cancel_refund_and_restores_seats(self):
        b = self.agent.book("R100", "Asha", 2)
        self.assertEqual(self.agent.cancel(b.booking_id), b.total_fare)  # >24h
        self.assertEqual(self.agent.seats_available("R100"), 40)
        with self.assertRaises(TicketingError):
            self.agent.cancel(b.booking_id)

    def test_partial_refund_within_24h(self):
        b = self.agent.book("R200", "Asha", 1)  # departs in 6h
        self.assertEqual(self.agent.cancel(b.booking_id), b.total_fare * 0.5)

    def test_validation(self):
        with self.assertRaises(TicketingError):
            self.agent.book("R100", "", 1)
        with self.assertRaises(TicketingError):
            self.agent.book("R100", "A", 99)
        with self.assertRaises(TicketingError):
            self.agent.book("NOPE", "A", 1)

    def test_natural_language(self):
        out = self.agent.handle("book 2 tickets for Asha from Central to Airport as student")
        self.assertIn("BK00001", out)
        self.assertIn("80.00", out)
        self.assertIn("Cancelled", self.agent.handle("cancel BK00001"))
        self.assertIn("No routes", self.agent.handle("book from A to B"))


if __name__ == "__main__":
    unittest.main()
