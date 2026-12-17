from django.test import SimpleTestCase, TestCase


class HealthCheckTests(SimpleTestCase):
    def test_health_endpoint_returns_ok_without_db_queries(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_health_endpoint_rejects_post(self):
        response = self.client.post("/health")
        self.assertEqual(response.status_code, 405)


class HealthCheckQueryCountTests(TestCase):
    def test_health_endpoint_executes_zero_queries(self):
        with self.assertNumQueries(0):
            response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})
