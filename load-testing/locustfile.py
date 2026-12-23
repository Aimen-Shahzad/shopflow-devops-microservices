import random
from locust import HttpUser, between, task


class ShopFlowUser(HttpUser):
    wait_time = between(0.1, 0.4)

    @task(5)
    def browse_recommendations(self):
        self.client.get(
            "/api/products/recommendations?intensity=4000",
            name="/api/products/recommendations",
        )

    @task(3)
    def list_products(self):
        self.client.get("/api/products", name="/api/products")

    @task(2)
    def view_orders(self):
        self.client.get("/api/orders", name="/api/orders")

    @task(1)
    def place_order(self):
        payload = {
            "user_id": random.choice([1, 2, 3]),
            "product_id": random.choice([1, 2, 3, 4, 5]),
            "quantity": 1,
        }
        with self.client.post("/api/orders", json=payload, catch_response=True, name="/api/orders [POST]") as resp:
            if resp.status_code in (200, 201, 400):
                resp.success()
            else:
                resp.failure(f"Unexpected status {resp.status_code}")
