from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import LiveServerTestCase
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver import Keys
from selenium.webdriver.support import expected_conditions as EC
from django.urls import reverse
from pokemon.tests.helpers import load_sample_pokemon

class HomePageTest(LiveServerTestCase):
    
    def setUp(self):
        super().setUp()
        load_sample_pokemon()
        self.browser = webdriver.Chrome()
    
    def tearDown(self):
        self.browser.quit()
        super().tearDown()
            
    def test_home_page_title(self):
        self.browser.get(self.live_server_url + reverse("home"))
        self.assertEqual(self.browser.title, "Home")
                 
    def test_home_page_loads(self):
        self.browser.get(self.live_server_url + reverse("home"))
        body = self.browser.find_element(By.TAG_NAME, "body")
        self.assertTrue(body.is_displayed())
    
    def test_search_bar_present(self):
        self.browser.get(self.live_server_url + reverse("home"))
        search_bar = self.browser.find_element(By.CLASS_NAME, "search-input")
        self.assertIsNotNone(search_bar)
        
    def test_hero_pokemon_content(self):
        self.browser.get(self.live_server_url + reverse("home"))

        WebDriverWait(self.browser, 10).until(
            lambda driver: driver.execute_script("""
                const img = document.querySelector('.pokemon-image');
                return img && img.complete && img.naturalWidth > 0;
            """)
        )

        image = self.browser.find_element(By.CLASS_NAME, "pokemon-image")
        type = self.browser.find_element(By.CLASS_NAME, "pokemon-tag-type")
        pokedex_num = self.browser.find_element(By.CLASS_NAME, "pokemon-tag-id")
        top_stat = self.browser.find_element(By.CLASS_NAME, "pokemon-tag-stats")
        
        self.assertTrue(image.is_displayed())
        self.assertTrue(type.is_displayed())
        self.assertTrue(pokedex_num.is_displayed())
        self.assertTrue(top_stat.is_displayed())
        
    def test_featured_pokemon_exist(self):
        self.browser.get(self.live_server_url + reverse("home"))
        self.browser.find_element(By.TAG_NAME, 'body').send_keys(Keys.END) ##Scroll down to the featured pokemon section that has lazy loading

        cards = self.browser.find_elements(By.CLASS_NAME, "poke-card")
        self.assertEqual(len(cards), 8)
        
    def test_featured_pokemon_img_loads(self):
        self.browser.get(self.live_server_url + reverse("home"))

        cards = WebDriverWait(self.browser, 10).until(
            lambda driver: driver.find_elements(
                By.CLASS_NAME, "poke-card"
            )
        )

        for card in cards:
            image = card.find_element(By.TAG_NAME, "img")
            self.browser.execute_script(
                "arguments[0].scrollIntoView({block: 'center'});",
                image
            )

            WebDriverWait(self.browser, 10).until(
                lambda driver: driver.execute_script(
                    "return arguments[0].complete && "
                    "arguments[0].naturalWidth > 0;",
                    image
                )
            )
     
    def test_featured_pokemon_content(self):
        self.browser.get(self.live_server_url + reverse("home"))
        types = self.browser.find_element(By. CLASS_NAME, "type-badge")
        name = self.browser.find_element(By. CLASS_NAME, "poke-card-name")
        id = self.browser.find_element(By. CLASS_NAME, "poke-card-id")

        self.assertIsNotNone(types)
        self.assertIsNotNone(name)
        self.assertIsNotNone(id)
        
    def test_featured_pokemon_redirect(self):
        self.browser.get(self.live_server_url + reverse("home"))
        card = self.browser.find_element(By.CLASS_NAME, "poke-card")
        link = card.find_element(By.TAG_NAME, "a")
        expected_url = link.get_attribute("href")
        link.click()
        self.assertEqual(self.browser.current_url, expected_url)
    
    def test_browse_card_content(self):
        self.browser.get(self.live_server_url + reverse("home"))
        resources = self.browser.find_element(By.CLASS_NAME, "resources")
        links = [link.get_attribute("href") for link in resources.find_elements(By.TAG_NAME, "a")]
        self.assertEqual(links, [self.live_server_url + reverse("api_index"), "https://github.com/philquake"])
        
        # resources = self.browser.find_element(By.CLASS_NAME, "community")
        # links = resources.find_elements(By.TAG_NAME, "a")
        # self.assertEqual(
        # links[2].get_attribute("href"),"https://github.com/philquake")
        
    def test_browse_card_redirects(self):
        self.browser.get(self.live_server_url + reverse("home"))
        card = self.browser.find_element(By.CLASS_NAME, "browse-card")
        link = card.find_element(By.TAG_NAME, "a")
        expected_url = link.get_attribute("href")
        link.click()
        self.assertEqual(self.browser.current_url, expected_url)
        
    def test_view_all_button(self):
        self.browser.get(self.live_server_url + reverse("home"))
        view_all = self.browser.find_element(By.CLASS_NAME, "view-all")
        self.assertIsNotNone(view_all)
    
    def test_view_all_redirect(self):
        self.browser.get(self.live_server_url + reverse("home"))
        view_all = self.browser.find_element(By.CLASS_NAME, "view-all")
        view_all.click()
        self.assertEqual(self.browser.current_url, self.live_server_url + reverse("pokedex"))


class HomeHeroTest(StaticLiveServerTestCase):
    """The hero slider needs main.js, which plain LiveServerTestCase doesn't serve."""

    def setUp(self):
        super().setUp()
        load_sample_pokemon()
        self.browser = webdriver.Chrome()

    def tearDown(self):
        self.browser.quit()
        super().tearDown()

    def _hero_name(self):
        return self.browser.find_element(By.CSS_SELECTOR, ".flood-slide.is-active .pokemon-image").get_attribute("alt")

    def test_hero_next_and_previous(self):
        self.browser.get(self.live_server_url + reverse("home"))
        wait = WebDriverWait(self.browser, 10)
        idle = (By.CSS_SELECTOR, ".flood:not(.is-busy)")
        first = self._hero_name()

        wait.until(EC.element_to_be_clickable((By.CLASS_NAME, "flood-next"))).click()
        wait.until(lambda driver: self._hero_name() != first)
        wait.until(EC.presence_of_element_located(idle))
        self.assertEqual(len(self.browser.find_elements(By.CSS_SELECTOR, ".flood-slide.is-active")), 1)

        self.browser.find_element(By.CLASS_NAME, "flood-prev").click()
        wait.until(lambda driver: self._hero_name() == first)

    def test_hero_arrow_keys_and_dots(self):
        self.browser.get(self.live_server_url + reverse("home"))
        wait = WebDriverWait(self.browser, 10)
        first = self._hero_name()
        link = self.browser.find_element(By.CSS_SELECTOR, ".flood-slide.is-active .flood-open")
        link.send_keys(Keys.ARROW_RIGHT)
        wait.until(lambda driver: self._hero_name() != first)
        # Focus follows to the new slide's link, so the keyboard keeps working.
        self.assertIn(self._hero_name(), self.browser.switch_to.active_element.text)

        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".flood:not(.is-busy)")))
        dots = self.browser.find_elements(By.CLASS_NAME, "flood-dot")
        dots[0].click()
        wait.until(lambda driver: self._hero_name() == first)
        self.assertEqual(dots[0].get_attribute("aria-current"), "true")
