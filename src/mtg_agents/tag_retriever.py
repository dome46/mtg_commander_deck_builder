import os
import logging
import time
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException

# Configure logging for this module
logger = logging.getLogger(__name__)
# Set level to INFO to see all process messages, DEBUG if even more verbose output is needed
logger.setLevel(logging.INFO)
# Ensure handlers are not duplicated if this module is reloaded in interactive environments
if not logger.handlers:
    handler = logging.StreamHandler() # Outputs to console
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)

class TagRetriever:
    """
    Retrieves card tags from Scryfall Tagger by loading the page in a headless browser.
    Dynamically uses webdriver-manager for local runs and a system driver for Docker.
    """
    TAGGER_BASE_URL = "https://tagger.scryfall.com/card"

    def get_tags(self, commander_card_data: dict) -> list[str]:
        """
        Fetches and parses card tags from the Scryfall Tagger page for a given commander.
        """
        set_code = commander_card_data.get("set")
        collector_number = commander_card_data.get("collector_number")

        if not set_code or not collector_number:
            logger.warning("Commander card data is missing 'set' or 'collector_number'. Cannot retrieve tags.")
            return []

        commander_name = commander_card_data.get("name", "Unknown Commander")
        url = f"{self.TAGGER_BASE_URL}/{set_code}/{collector_number}"
        logger.info(f"Fetching tags for {commander_name} from {url}")

        options = webdriver.ChromeOptions()
        options.add_argument("--headless")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_argument("--window-size=1920,1080")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
        
        driver = None
        try:
            if os.getenv("RUNNING_IN_DOCKER"):
                service = ChromeService(executable_path="/usr/bin/chromedriver")
                options.binary_location = "/usr/bin/chromium"
                driver = webdriver.Chrome(service=service, options=options)
            else:
                from webdriver_manager.chrome import ChromeDriverManager
                driver = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()), options=options)

            logger.info(f"Loading page: {url}")
            driver.set_page_load_timeout(20)
            driver.get(url)
            logger.info("Page loaded, waiting for tags to appear...")

            # Try to wait for tags with multiple selectors and fallback strategies
            tags = self._extract_tags_with_fallback(driver)
            
            if tags:
                logger.info(f"Successfully retrieved {len(tags)} tags")
            else:
                logger.warning(f"No tags found for {commander_name} - page may have loaded but no tags were present")
            
            return tags

        except TimeoutException as e:
            logger.warning(f"Timeout while fetching tags for {commander_name}: {e}")
            logger.info("Attempting fallback tag extraction...")
            try:
                if driver:
                    tags = self._extract_tags_with_fallback(driver)
                    if tags:
                        logger.info(f"Fallback extraction succeeded, found {len(tags)} tags")
                        return tags
            except Exception as fallback_error:
                logger.error(f"Fallback extraction also failed: {fallback_error}")
            return []
            
        except WebDriverException as e:
            logger.error(f"WebDriver error while fetching tags: {e}")
            return []
        except Exception as e:
            logger.error(f"An error occurred while fetching tags with Selenium: {e}", exc_info=True)
            return []
        finally:
            if driver:
                try:
                    driver.quit()
                except Exception as e:
                    logger.warning(f"Error closing WebDriver: {e}")

    def _extract_tags_with_fallback(self, driver) -> list[str]:
        """
        Extracts tags from the page with multiple fallback strategies.
        """
        try:
            # Try primary selector first with shorter timeout
            logger.info("Trying primary selector...")
            WebDriverWait(driver, 5).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "a[href^='/tags/card/']"))
            )
            soup = BeautifulSoup(driver.page_source, 'html.parser')
            tags = [
                tag.get_text(strip=True)
                for tag in soup.select(".taggings a[href^='/tags/card/']")
                if tag.get_text(strip=True)
            ]
            if tags:
                return tags
        except TimeoutException:
            logger.info("Primary selector timeout, trying fallback selector...")
        
        try:
            # Fallback: try to wait for any link element
            WebDriverWait(driver, 3).until(
                EC.presence_of_all_elements_located((By.TAG_NAME, "a"))
            )
        except:
            pass
        
        # Parse whatever we have loaded
        soup = BeautifulSoup(driver.page_source, 'html.parser')
        
        # Multiple fallback selectors
        selectors = [
            ".taggings a[href^='/tags/card/']",
            ".taggings a",
            "[class*='tag'] a",
            "a[href*='/tags/']"
        ]
        
        for selector in selectors:
            logger.info(f"Trying selector: {selector}")
            tags = [
                tag.get_text(strip=True)
                for tag in soup.select(selector)
                if tag.get_text(strip=True)
            ]
            if tags:
                logger.info(f"Successfully extracted {len(tags)} tags with selector: {selector}")
                return tags
        
        logger.warning("No tags found with any selector")
        return []
