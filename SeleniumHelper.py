import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException


class SeleniumHelp:
    def __init__(self):
        self.options = ChromeOptions()
        self.options.add_argument("--headless")
        self.options.add_argument("--no-sandbox")
        self.options.add_argument("--no-gpu")
        self.options.add_argument('--disable-dev-shm-usage')
        self.options.add_argument('--disable-infobars')
        self.options.add_argument('--ignore-certificate-errors')
        self.options.add_argument('--ignore-ssl-errors')

        self.driver = webdriver.Chrome(options=self.options)

    def __del__(self):
        self.driver.close()
        self.driver.quit()

        message = f"completed fetch operation of {datetime.datetime.now()}" \
                  f" (the same operation applies for checking status and fetching" \
                  f" data from website to add it to database after that)\n"

        with open("logs.txt", "a") as logs:
            logs.write(message)

    def open_page_and_return_elems(self, href, params_array):
        self.driver.get(href)

        with ThreadPoolExecutor() as executor:
            futures = [executor.submit(self.__get_particular_element,
                                       param['by_what'],
                                       param['value'],
                                       param['attribute_name'])
                       for param in params_array]
            results = [future.result() for future in as_completed(futures)]

        return results

    def find_expiration_info_on_page(self, href, by_what, value):
        self.driver.get(href)

        try:
            expiration_container = self.__get_particular_element(by_what, value, "")['elem']
            print("regular href: ", href)
        except:
            print("excepted href: ", href)
            return None

        return expiration_container.get_attribute("class")

    def __get_particular_element(self, by_what, value, attribute_name):
        return self.__try_find_details_element_on_page(by_what, value, attribute_name)

    def __try_find_details_element_on_page(self, by_what, value, attribute_name):
        by = self.__get_by_what(by_what)

        if by is None:
            return None

        try:
            elem = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((by, value))
            )
            return {'elem': elem, 'attribute_name': attribute_name}
        except TimeoutException:

            message = f"{datetime.datetime.now()}: element {attribute_name} was not found on page, position: "

            with open("logs.txt", "a") as logs:
                logs.write(message)

            return None

    def __get_by_what(self, by_what):

        options = {
            "id": By.ID,
            "class": By.CLASS_NAME,
            "xpath": By.XPATH
        }

        return options[by_what]






