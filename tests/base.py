"""Shared database fixtures for product tests."""
import logging
from unittest import TestCase
from service import app
from service.models import Product, db


class ProductTestCase(TestCase):
    """Use a clean product database for every test."""

    @classmethod
    def setUpClass(cls):
        """Configure testing on the already initialized application."""
        app.config.update(TESTING=True, DEBUG=False)
        app.logger.setLevel(logging.CRITICAL)

    @classmethod
    def tearDownClass(cls):
        """Close the session when the test class finishes."""
        db.session.close()

    def setUp(self):
        """Reset database contents before each test."""
        db.session.query(Product).delete()
        db.session.commit()

    def tearDown(self):
        """Remove the current session after each test."""
        db.session.remove()
