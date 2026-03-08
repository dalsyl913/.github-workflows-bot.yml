"""TikTok Auto-Post Bot.

Uses OpenAI to generate video captions/descriptions and posts them to TikTok
using the configured credentials from environment variables.
"""

import os
import time
import logging

from openai import OpenAI
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration (read from environment variables set by the workflow)
# ---------------------------------------------------------------------------
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")
if not OPENAI_API_KEY:
    raise EnvironmentError(
        "OPENAI_API_KEY environment variable is not set. "
        "Add it as a GitHub repository secret named OPENAI_API_KEY."
    )
TIKTOK_USERNAME = os.environ.get("TIKTOK_USERNAME", "")
TIKTOK_PASSWORD = os.environ.get("TIKTOK_PASSWORD", "")
TIKTOK_SESSION_TOKEN = os.environ.get("TIKTOK_SESSION_TOKEN", "")

TIKTOK_LOGIN_URL = "https://www.tiktok.com/login/phone-or-email/email"


def generate_caption() -> str:
    """Use OpenAI to generate a trending short-form video caption."""
    client = OpenAI(api_key=OPENAI_API_KEY)
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a creative social-media copywriter. "
                    "Write a short, catchy TikTok caption (max 150 characters) "
                    "with relevant hashtags that would appeal to a broad audience."
                ),
            },
            {
                "role": "user",
                "content": "Generate a trending TikTok caption for today.",
            },
        ],
        max_tokens=100,
    )
    caption = response.choices[0].message.content.strip()
    logger.info("Generated caption: %s", caption)
    return caption


def build_driver() -> webdriver.Chrome:
    """Build a headless Chrome WebDriver."""
    options = Options()
    options.add_argument("--headless")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")

    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)
    return driver


def inject_session_token(driver: webdriver.Chrome, session_token: str) -> None:
    """Inject the TikTok session cookie so we skip interactive login."""
    driver.get("https://www.tiktok.com")
    driver.add_cookie(
        {
            "name": "sessionid",
            "value": session_token,
            "domain": ".tiktok.com",
            "path": "/",
            "secure": True,
            "httpOnly": True,
        }
    )
    driver.refresh()
    logger.info("Session token injected.")


def login_with_credentials(driver: webdriver.Chrome) -> None:
    """Log in to TikTok using username/password when no session token is set."""
    logger.info("Logging in with username/password …")
    driver.get(TIKTOK_LOGIN_URL)
    wait = WebDriverWait(driver, 20)

    username_field = wait.until(EC.presence_of_element_located((By.NAME, "username")))
    username_field.send_keys(TIKTOK_USERNAME)

    password_field = driver.find_element(By.XPATH, "//input[@type='password']")
    password_field.send_keys(TIKTOK_PASSWORD)

    login_btn = driver.find_element(
        By.XPATH, "//button[@data-e2e='login-button']"
    )
    login_btn.click()
    time.sleep(5)
    logger.info("Login submitted.")


def post_caption(driver: webdriver.Chrome, caption: str) -> None:
    """Navigate to the TikTok upload page and fill in the caption field."""
    upload_url = "https://www.tiktok.com/upload"
    driver.get(upload_url)
    wait = WebDriverWait(driver, 30)

    # Wait for the caption / description textarea
    caption_field = wait.until(
        EC.presence_of_element_located(
            (By.XPATH, "//div[@data-e2e='caption-input']//div[@contenteditable='true']")
        )
    )
    # Clear existing content via JavaScript (more reliable for contenteditable divs)
    driver.execute_script("arguments[0].innerHTML = '';", caption_field)
    caption_field.send_keys(caption)
    logger.info("Caption entered on upload page.")

    # NOTE: An actual video file upload is required to publish.
    # This step demonstrates that the caption has been populated.
    # Extend this function to attach a video and click the publish button
    # once you have a video source available.
    logger.info(
        "Upload page ready. Attach a video file and click Publish to complete."
    )


def main() -> None:
    caption = generate_caption()

    driver = build_driver()
    try:
        if TIKTOK_SESSION_TOKEN:
            inject_session_token(driver, TIKTOK_SESSION_TOKEN)
        else:
            login_with_credentials(driver)

        post_caption(driver, caption)
    finally:
        driver.quit()
        logger.info("Browser closed.")


if __name__ == "__main__":
    main()
