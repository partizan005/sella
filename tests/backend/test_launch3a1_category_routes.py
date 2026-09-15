from __future__ import annotations

import unittest

from bot.fastapi_server import create_app


class Launch3A1CategoryRouteContracts(unittest.TestCase):
    def test_control_category_routes_are_native(self):
        app = create_app(initialize_observability=False)
        operations = {
            (method, route.path)
            for route in app.routes
            for method in (route.methods or set())
        }
        self.assertIn(("POST", "/control/categories/list"), operations)
        self.assertIn(("POST", "/control/categories/save"), operations)

    def test_public_home_remains_the_single_public_taxonomy_transport(self):
        app = create_app(initialize_observability=False)
        paths = {route.path for route in app.routes}
        self.assertIn("/public/home", paths)
        self.assertNotIn("/public/categories", paths)


if __name__ == "__main__":
    unittest.main()
