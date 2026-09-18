from __future__ import annotations

import unittest

from bot.fastapi_server import create_app


class Launch3A1CategoryRouteContracts(unittest.TestCase):
    def test_category_routes_are_native(self):
        app = create_app(initialize_observability=False)
        operations = {
            (method, route.path)
            for route in app.routes
            for method in (route.methods or set())
        }
        for operation in (
            ("GET", "/public/categories"),
            ("POST", "/seller/taxonomy"),
            ("POST", "/control/categories/list"),
            ("POST", "/control/categories/create"),
            ("POST", "/control/categories/save"),
            ("POST", "/control/categories/archive"),
            ("POST", "/control/subcategories/create"),
            ("POST", "/control/subcategories/save"),
            ("POST", "/control/subcategories/archive"),
        ):
            self.assertIn(operation, operations)

    def test_existing_public_home_route_is_preserved(self):
        app = create_app(initialize_observability=False)
        paths = {route.path for route in app.routes}
        self.assertIn("/public/home", paths)
        self.assertIn("/public/categories", paths)


if __name__ == "__main__":
    unittest.main()
