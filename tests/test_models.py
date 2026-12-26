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

"""
Test cases for Product Model

Test cases can be run with:
    nosetests
    coverage report -m

While debugging just these tests it's convenient to use this:
    nosetests --stop tests/test_models.py:TestProductModel

"""
import logging
from decimal import Decimal
from service.models import Product, Category, DataValidationError, db
from tests.base import ProductTestCase
from tests.factories import ProductFactory


######################################################################
#  P R O D U C T   M O D E L   T E S T   C A S E S
######################################################################
# pylint: disable=too-many-public-methods
class TestProductModel(ProductTestCase):
    """Test Cases for Product Model"""

    ######################################################################
    #  T E S T   C A S E S
    ######################################################################

    def test_create_a_product(self):
        """It should Create a product and assert that it exists"""
        product = Product(name="Fedora", description="A red hat", price=12.50, available=True, category=Category.CLOTHS)
        self.assertEqual(str(product), "<Product Fedora id=[None]>")
        self.assertTrue(product is not None)
        self.assertEqual(product.id, None)
        self.assertEqual(product.name, "Fedora")
        self.assertEqual(product.description, "A red hat")
        self.assertEqual(product.available, True)
        self.assertEqual(product.price, 12.50)
        self.assertEqual(product.category, Category.CLOTHS)

    def test_add_a_product(self):
        """It should Create a product and add it to the database"""
        products = Product.all()
        self.assertEqual(products, [])
        product = ProductFactory()
        product.id = None
        product.create()
        # Assert that it was assigned an id and shows up in the database
        self.assertIsNotNone(product.id)
        products = Product.all()
        self.assertEqual(len(products), 1)
        # Check that it matches the original product
        new_product = products[0]
        self.assertEqual(new_product.name, product.name)
        self.assertEqual(new_product.description, product.description)
        self.assertEqual(Decimal(new_product.price), product.price)
        self.assertEqual(new_product.available, product.available)
        self.assertEqual(new_product.category, product.category)

    def test_read_a_product(self):
        """It should Read a product by its ID"""
        product = ProductFactory()
        logging.debug("Reading product: %s", product)
        product.create()
        self.assertIsNotNone(product.id)
        found = Product.find(product.id)
        self.assertIsNotNone(found)
        self.assertEqual(found.serialize(), product.serialize())
        self.assertIsNone(Product.find(-1))

    def test_update_a_product(self):
        """It should Update an existing product"""
        product = ProductFactory()
        logging.debug("Updating product: %s", product)
        product.create()
        product_id = product.id
        logging.debug("Created product: %s", product)
        product.name = "Updated product"
        product.description = "Updated description"
        product.price = Decimal("42.50")
        product.update()
        db.session.expire_all()
        found = Product.find(product_id)
        self.assertEqual(found.name, "Updated product")
        self.assertEqual(found.description, "Updated description")
        self.assertEqual(len(Product.all()), 1)
        self.assertEqual(found.price, Decimal("42.50"))

    def test_update_without_id(self):
        """It should reject updating a product without an ID"""
        product = ProductFactory(id=None)
        with self.assertRaises(DataValidationError):
            product.update()

    def test_delete_a_product(self):
        """It should Delete a product"""
        product = ProductFactory()
        product.create()
        product_id = product.id
        self.assertEqual(len(Product.all()), 1)
        product.delete()
        self.assertIsNone(Product.find(product_id))
        self.assertEqual(Product.all(), [])

    def test_list_all_products(self):
        """It should List all products"""
        self.assertEqual(Product.all(), [])
        products = ProductFactory.create_batch(5)
        for product in products:
            product.create()
        self.assertEqual({p.id for p in Product.all()}, {p.id for p in products})

    def test_find_by_name(self):
        """It should Find products with a matching name"""
        matching = ProductFactory.create_batch(2, name="Hat")
        other = ProductFactory(name="Shoes")
        for product in matching + [other]:
            product.create()
        found = list(Product.find_by_name("Hat"))
        self.assertEqual({p.id for p in found}, {p.id for p in matching})
        self.assertEqual(list(Product.find_by_name("Missing")), [])

    def test_find_by_category(self):
        """It should Find products by category"""
        matching = ProductFactory.create_batch(2, category=Category.FOOD)
        other = ProductFactory(category=Category.TOOLS)
        for product in matching + [other]:
            product.create()
        found = list(Product.find_by_category(Category.FOOD))
        self.assertEqual({p.id for p in found}, {p.id for p in matching})

    def test_find_by_availability(self):
        """It should Find products by either availability value"""
        available = ProductFactory(available=True)
        unavailable = ProductFactory(available=False)
        available.create()
        unavailable.create()
        self.assertEqual([p.id for p in Product.find_by_availability(True)], [available.id])
        self.assertEqual([p.id for p in Product.find_by_availability(False)], [unavailable.id])

    def test_find_by_price(self):
        """It should Find prices supplied as Decimal or string"""
        product = ProductFactory(price=Decimal("12.50"))
        product.create()
        other = ProductFactory(price=Decimal("10.00"))
        other.create()
        for price in (Decimal("12.50"), "12.50"):
            self.assertEqual([p.id for p in Product.find_by_price(price)], [product.id])

    def test_serialize_deserialize(self):
        """It should round-trip product data"""
        product = ProductFactory()
        data = product.serialize()
        restored = Product().deserialize(data)
        self.assertEqual(restored.name, product.name)
        self.assertEqual(restored.description, product.description)
        self.assertEqual(restored.price, product.price)
        self.assertEqual(restored.available, product.available)
        self.assertEqual(restored.category, product.category)

    def test_deserialize_invalid_data(self):
        """It should reject missing keys, invalid enums, types and booleans"""
        data = ProductFactory().serialize()
        for invalid in (None, {}, dict(data, category="INVALID"), dict(data, available="True")):
            with self.assertRaises(DataValidationError):
                Product().deserialize(invalid)
