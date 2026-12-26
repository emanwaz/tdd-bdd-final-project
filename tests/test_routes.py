######################################################################
# Copyright 2016, 2023 John J. Rofrano. All Rights Reserved.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
######################################################################
"""
Product API Service Test Suite

Test cases can be run with the following:
  nosetests -v --with-spec --spec-color
  coverage report -m
  codecov --token=$CODECOV_TOKEN

  While debugging just these tests it's convenient to use this:
    nosetests --stop tests/test_service.py:TestProductService
"""
import logging
from decimal import Decimal
from unittest.mock import patch
from service import app
from service.common import status
from service.models import Category
from tests.base import ProductTestCase
from tests.factories import ProductFactory

# Disable all but critical errors during normal test run
# uncomment for debugging failing tests
# logging.disable(logging.CRITICAL)

BASE_URL = "/products"


######################################################################
#  T E S T   C A S E S
######################################################################
# pylint: disable=too-many-public-methods
class TestProductRoutes(ProductTestCase):
    """Product Service tests"""

    def setUp(self):
        """Reset database before each request test."""
        super().setUp()
        self.client = app.test_client()

    ############################################################
    # Utility function to bulk create products
    ############################################################
    def _create_products(self, count: int = 1) -> list:
        """Factory method to create products in bulk"""
        products = []
        for _ in range(count):
            test_product = ProductFactory()
            response = self.client.post(BASE_URL, json=test_product.serialize())
            self.assertEqual(
                response.status_code, status.HTTP_201_CREATED, "Could not create test product"
            )
            new_product = response.get_json()
            test_product.id = new_product["id"]
            products.append(test_product)
        return products

    ############################################################
    #  T E S T   C A S E S
    ############################################################
    def test_index(self):
        """It should return the index page"""
        response = self.client.get("/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn(b"Product Catalog Administration", response.data)

    def test_health(self):
        """It should be healthy"""
        response = self.client.get("/health")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.get_json()
        self.assertEqual(data['message'], 'OK')

    # ----------------------------------------------------------
    # TEST CREATE
    # ----------------------------------------------------------
    def test_create_product(self):
        """It should Create a new Product"""
        test_product = ProductFactory()
        logging.debug("Test Product: %s", test_product.serialize())
        response = self.client.post(BASE_URL, json=test_product.serialize())
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        # Make sure location header is set
        location = response.headers.get("Location", None)
        self.assertIsNotNone(location)

        # Check the data is correct
        new_product = response.get_json()
        self.assertEqual(new_product["name"], test_product.name)
        self.assertEqual(new_product["description"], test_product.description)
        self.assertEqual(Decimal(new_product["price"]), test_product.price)
        self.assertEqual(new_product["available"], test_product.available)
        self.assertEqual(new_product["category"], test_product.category.name)

        response = self.client.get(location)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.get_json(), new_product)

    def test_create_product_with_no_name(self):
        """It should not Create a Product without a name"""
        product = self._create_products()[0]
        new_product = product.serialize()
        del new_product["name"]
        logging.debug("Product no name: %s", new_product)
        response = self.client.post(BASE_URL, json=new_product)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_create_product_no_content_type(self):
        """It should not Create a Product with no Content-Type"""
        response = self.client.post(BASE_URL, data="bad data")
        self.assertEqual(response.status_code, status.HTTP_415_UNSUPPORTED_MEDIA_TYPE)

    def test_create_product_wrong_content_type(self):
        """It should not Create a Product with wrong Content-Type"""
        response = self.client.post(BASE_URL, data={}, content_type="plain/text")
        self.assertEqual(response.status_code, status.HTTP_415_UNSUPPORTED_MEDIA_TYPE)

    def test_get_product(self):
        """It should Read a product"""
        product = self._create_products()[0]
        response = self.client.get(f"{BASE_URL}/{product.id}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.get_json()["name"], product.name)
        self.assertEqual(response.get_json()["id"], product.id)
        self.assertEqual(response.get_json()["description"], product.description)
        self.assertEqual(Decimal(response.get_json()["price"]), product.price)
        self.assertEqual(response.get_json()["available"], product.available)
        self.assertEqual(response.get_json()["category"], product.category.name)

    def test_get_product_not_found(self):
        """It should return 404 for a missing product"""
        response = self.client.get(f"{BASE_URL}/999999")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_update_product(self):
        """It should Update a product and persist the changes"""
        product = self._create_products()[0]
        data = product.serialize()
        data["name"] = "Updated product"
        data["price"] = "9.99"
        data["available"] = False
        response = self.client.put(f"{BASE_URL}/{product.id}", json=data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        updated = response.get_json()
        self.assertEqual(updated["id"], product.id)
        self.assertEqual(updated["name"], data["name"])
        self.assertEqual(Decimal(updated["price"]), Decimal(data["price"]))
        self.assertFalse(updated["available"])
        self.assertEqual(self.client.get(f"{BASE_URL}/{product.id}").get_json(), updated)

    def test_update_missing_product(self):
        """It should return 404 when updating a missing product"""
        response = self.client.put(f"{BASE_URL}/999999", json=ProductFactory().serialize())
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_update_bad_content_type(self):
        """It should reject a non-JSON update"""
        product = self._create_products()[0]
        response = self.client.put(f"{BASE_URL}/{product.id}", data="bad data")
        self.assertEqual(response.status_code, status.HTTP_415_UNSUPPORTED_MEDIA_TYPE)

    def test_delete_product(self):
        """It should Delete a product"""
        product = self._create_products()[0]
        count = self.get_product_count()
        response = self.client.delete(f"{BASE_URL}/{product.id}")
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(self.get_product_count(), count - 1)
        self.assertEqual(self.client.get(f"{BASE_URL}/{product.id}").status_code, status.HTTP_404_NOT_FOUND)

    def test_delete_missing_product(self):
        """It should allow an idempotent delete"""
        response = self.client.delete(f"{BASE_URL}/999999")
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

    def test_list_all_products(self):
        """It should List all products"""
        products = self._create_products(5)
        response = self.client.get(BASE_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual({p["id"] for p in response.get_json()}, {p.id for p in products})

    def test_list_by_name(self):
        """It should List products by matching name"""
        products = [ProductFactory(name="Hat"), ProductFactory(name="Hat"), ProductFactory(name="Shoes")]
        for product in products:
            product.create()
        response = self.client.get(BASE_URL, query_string={"name": "Hat"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual({p["id"] for p in response.get_json()}, {p.id for p in products[:2]})
        response = self.client.get(BASE_URL, query_string={"name": "Missing"})
        self.assertEqual(response.get_json(), [])

    def test_list_by_category(self):
        """It should List products by category"""
        matching = ProductFactory(category=Category.FOOD)
        matching.create()
        ProductFactory(category=Category.TOOLS).create()
        response = self.client.get(BASE_URL, query_string={"category": "FOOD"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual([p["id"] for p in response.get_json()], [matching.id])

    def test_list_by_availability(self):
        """It should List available and unavailable products"""
        for value in (True, False):
            ProductFactory(available=value).create()
        for value in (True, False):
            response = self.client.get(BASE_URL, query_string={"available": str(value).lower()})
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            self.assertEqual(len(response.get_json()), 1)
            self.assertEqual(response.get_json()[0]["available"], value)

    def test_list_by_multiple_attributes(self):
        """It should apply all supplied filters"""
        product = ProductFactory(name="Hat", category=Category.CLOTHS, available=False)
        product.create()
        ProductFactory(name="Hat", category=Category.CLOTHS, available=True).create()
        ProductFactory(name="Hat", category=Category.FOOD, available=False).create()
        response = self.client.get(BASE_URL, query_string={
            "name": "Hat", "category": "CLOTHS", "available": "false"
        })
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual([p["id"] for p in response.get_json()], [product.id])
        response = self.client.get(BASE_URL, query_string={"category": "CLOTHS", "available": "false"})
        self.assertEqual([p["id"] for p in response.get_json()], [product.id])

    def test_invalid_filters(self):
        """It should reject invalid category and availability values"""
        for query in ({"available": "maybe"}, {"category": "INVALID"}):
            response = self.client.get(BASE_URL, query_string=query)
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_method_not_allowed(self):
        """It should reject unsupported HTTP methods"""
        response = self.client.patch(BASE_URL)
        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    @patch("service.routes.Product.all", side_effect=RuntimeError("Database unavailable"))
    def test_internal_server_error(self, mock_all):
        """It should return a 500 error when the database is unavailable"""
        with patch.dict(app.config, {"PROPAGATE_EXCEPTIONS": False}):
            response = self.client.get(BASE_URL)
        self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        mock_all.assert_called_once()

    ######################################################################
    # Utility functions
    ######################################################################

    def get_product_count(self):
        """save the current number of products"""
        response = self.client.get(BASE_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.get_json()
        # logging.debug("data = %s", data)
        return len(data)
