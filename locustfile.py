"""Local Locust load test for HerAscend (run against local SQLite server with mocked APIs only)."""

from locust import HttpUser, between, task


class HerAscendUser(HttpUser):
    wait_time = between(0.5, 1.5)

    @task(3)
    def health_check(self):
        self.client.get('/health/')

    @task(3)
    def home_page(self):
        self.client.get('/')

    @task(2)
    def login_and_privacy(self):
        self.client.get('/login/')
        self.client.get('/privacy/')

    @task(1)
    def register_page(self):
        self.client.get('/register/')
