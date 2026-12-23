import os
import time
from pathlib import Path

import pytest
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

APP_URL = os.getenv("APP_URL", "http://127.0.0.1:8000")
SELENIUM_REMOTE_URL = os.getenv("SELENIUM_REMOTE_URL", "")
SCREENSHOT_DIR = Path(os.getenv("SCREENSHOT_DIR", "screenshots"))
SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    setattr(item, f"rep_{rep.when}", rep)


@pytest.fixture()
def driver(request):
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1440,900")

    if SELENIUM_REMOTE_URL:
        drv = webdriver.Remote(command_executor=SELENIUM_REMOTE_URL, options=options)
    else:
        drv = webdriver.Chrome(options=options)

    drv.implicitly_wait(5)
    yield drv

    # Always capture screenshot on failure (required by assignment Stage 5d)
    rep_call = getattr(request.node, "rep_call", None)
    if rep_call and rep_call.failed:
        shot_path = SCREENSHOT_DIR / f"FAIL_{request.node.name}_{int(time.time())}.png"
        drv.save_screenshot(str(shot_path))
        print(f"[SELENIUM] Failure screenshot saved to {shot_path}")

    drv.quit()


def test_open_application_and_view_products(driver):
    driver.get(APP_URL)
    wait = WebDriverWait(driver, 15)
    assert "ShopFlow Microservices Store" in driver.title

    wait.until(
        lambda d: len(d.find_elements(By.CSS_SELECTOR, "#products-body tr[data-product-id]")) >= 3
    )
    rows = driver.find_elements(By.CSS_SELECTOR, "#products-body tr[data-product-id]")
    assert len(rows) >= 3
    driver.save_screenshot(str(SCREENSHOT_DIR / "01_homepage_products.png"))


def test_create_order_and_verify_order_status(driver):
    driver.get(APP_URL)
    wait = WebDriverWait(driver, 15)
    wait.until(
        lambda d: len(d.find_elements(By.CSS_SELECTOR, "#products-body tr[data-product-id]")) >= 1
    )
    wait.until(
        lambda d: len(d.find_elements(By.CSS_SELECTOR, "#user-select option")) >= 1
    )

    qty_input = driver.find_element(By.ID, "quantity-input")
    qty_input.clear()
    qty_input.send_keys("2")

    driver.find_element(By.ID, "submit-order-btn").click()

    msg = wait.until(EC.visibility_of_element_located((By.ID, "order-message")))
    assert "confirmed" in msg.text.lower()

    wait.until(
        lambda d: len(d.find_elements(By.CSS_SELECTOR, "#orders-body tr[data-order-id]")) >= 1
    )
    order_rows = driver.find_elements(By.CSS_SELECTOR, "#orders-body tr[data-order-id]")
    assert "CONFIRMED" in order_rows[0].text
    driver.save_screenshot(str(SCREENSHOT_DIR / "02_order_created.png"))


def test_invalid_order_quantity_shows_validation_error(driver):
    driver.get(APP_URL)
    wait = WebDriverWait(driver, 15)
    wait.until(
        lambda d: len(d.find_elements(By.CSS_SELECTOR, "#products-body tr[data-product-id]")) >= 1
    )

    qty_input = driver.find_element(By.ID, "quantity-input")
    qty_input.clear()
    qty_input.send_keys("0")

    driver.find_element(By.ID, "submit-order-btn").click()

    msg = wait.until(EC.visibility_of_element_located((By.ID, "order-message")))
    assert "invalid quantity" in msg.text.lower()
    driver.save_screenshot(str(SCREENSHOT_DIR / "03_invalid_input_handled.png"))
