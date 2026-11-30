from django.test import SimpleTestCase


class FrontendSmokeTests(SimpleTestCase):
    def test_home_page_loads(self):
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)
