import asyncio
import datetime
import random
import sys
import typing
import ssl

import aiohttp
from aiohttp import TCPConnector

from bs4 import BeautifulSoup
from SeleniumHelper import SeleniumHelp


class Scrapper:

    def __init__(self):
        #self.href = "https://www.pepper.ru/search"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                          "AppleWebKit/537.36 (KHTML, like Gecko)"
                          "Chrome/125.0.0.0 Safari/537.36"
        }

    async def fetch_page(self, params, href: str):
        ssl_context = ssl.create_default_context()
        if "localhost" in href:
            print("localhost")
            ssl_context.check_hostname = False
            ssl_context.verify_mode = ssl.CERT_NONE

        async with aiohttp.ClientSession(connector=TCPConnector(ssl=ssl_context)) as session:
            try:
                async with session.get(href, params=params, headers=self.headers) as response:

                    status_code = response.status

                    success = False

                    if status_code == 502:
                        message = f"gateway blocked request to {href}"
                    elif status_code == 500:
                        message = f"internal server error on {href}"
                    elif status_code == 404:
                        message = f"resource {href} was not reachable or not found"
                    elif status_code == 403:
                        message = f"resource {href} forbidded request"
                    elif status_code == 401:
                        message = f"resource {href} requires user to be authenticate"
                    elif 200 <= status_code < 300:
                        message = f"request to resource {href} was approved"
                        success = True
                    else:
                        message = f"unknown error on try to reach resource {href}"

                    with open("logs.txt", 'a') as logs:
                        logs.write(str(status_code) + " " + message + f", time: {datetime.datetime.now()}\n")

                    if not success:
                        return None

                    return await response.text()
            except aiohttp.InvalidURL as e:
                with open("logs.txt", 'a') as logs:
                    logs.write("invalid url, " + str(e) + f", time: {datetime.datetime.now()}\n")

    async def collect_main_deals_data(self, params, href, category_id, category_name):
        search_page = await self.fetch_page(params, href)

        if search_page is None:
            return

        soup = BeautifulSoup(search_page, features="html.parser")

        links = soup.find_all("a", class_="thread-title--list")

        parsed_posts_data = {}

        count = 0
        for link in links:
            #if not link.get("title").lower().__contains__(params['q']):
             #   continue
            try:
                link_title = link.get("title")
                link_href = str(link.get("href"))
                main_data = {}
                data_object = {}

                link_main_container = link.find_parent("article")

                container_classes = link_main_container.get('class')

                if "thread--expired" in container_classes:
                    continue
                else:
                    deal_price_container = link_main_container.findChild("span", class_="thread-price")
                    deal_item_img_container = link_main_container.findChild("span", class_="imgFrame")

                    price = None if not deal_price_container.contents \
                        else deal_price_container.contents[0].split("₽")[0].replace(" ", "")

                    img_src = None if not deal_item_img_container.findChild("img") \
                        else deal_item_img_container.findChild("img").get("src")

                    main_data['price'] = int(price)
                    main_data['imgHref'] = img_src
                main_data["title"] = link_title
                main_data["href"] = link_href
                main_data["id"] = link_href.split("/")[-1].split("-")[-1]
                main_data["categoryId"] = category_id
                main_data["categoryName"] = category_name

                if None in main_data.values():
                    print("element from page does not match default model acceptable for pepper.ru")
                    raise ValueError

                data_object["main"] = main_data

                parsed_posts_data[count] = data_object

                count += 1
            except:
                continue

        return parsed_posts_data

    async def collect_detailed_deals_data(self, main_data_dictionary: dict[int, dict[str, dict[str, typing.Any]]]):
        selenium_helper = SeleniumHelp()

        main_data_dictionary_len = len(main_data_dictionary)

        count = 0
        for value in main_data_dictionary.values():
            found_time = datetime.datetime.now()
            detailed_post_data = await self.__get_detailed_deal_data(value['main']['href'], selenium_helper, count)
            main_data_dictionary[count]['details'] = detailed_post_data
            main_data_dictionary[count]['main']['found'] = found_time
            count += 1
            sys.stdout.write(f"\rfetching details : {count}/{main_data_dictionary_len}")
            sys.stdout.flush()
        print("\n")

        return main_data_dictionary

    '''async def get_expired_deals_ids_list(self, posts_hrefs: list[dict[str, str]]):
        selenium_helper = SeleniumHelp()

        expired_deals_ids = []
        for item in posts_hrefs:
            deal_id = item['id']
            deal_href = item['href']
            full_id = f"thread_details_{deal_id}"

            expiration_container_classes = selenium_helper.find_expiration_info_on_page(deal_href, 'id', full_id)

            if expiration_container_classes is None:
                continue
            elif "thread--expired" in expiration_container_classes:
                expired_deals_ids.append(deal_id)

            await asyncio.sleep(random.random() + 0.5)

        #selenium_helper.driver.close()
        return expired_deals_ids'''

    async def send_insert_occured_notification(self):
        server_href = "https://localhost:7274/Home/DealsGotImported"

        await self.fetch_page({}, server_href)

    async def __get_detailed_deal_data(self, href, selenium_helper: SeleniumHelp, count):
        elems = selenium_helper.open_page_and_return_elems(href=href, params_array=[
            {
                'by_what': "class",
                'value': "text--color-brandPrimary",
                'attribute_name': "MarketPlaceName"
            },
            {
                'by_what': "class",
                'value': "cept-vote-temp",
                'attribute_name': "Rating"
            },
            {
                'by_what': "xpath",
                'value': "/html/body/main/div[3]/div[2]/div[2]/div/div[1]/div[1]/div/section/div/div[2]/div[2]/div["
                         "5]/button",
                'attribute_name': "MarketPlacePageHref",
            }
        ])

        if None in elems:
            print("Some of elements was not found")

            message = f"{count}\n"

            with open("logs.txt", "a") as logs:
                logs.write(message)

            return None

        details_obj = {}
        for elem in elems:

            if elem['attribute_name'] == 'MarketPlacePageHref':
                result = elem['elem'].get_attribute('href')
            else:
                result = elem['elem'].text

            if result == "Новое":
                result = '0°'

            details_obj[elem['attribute_name']] = result

        return details_obj

    async def collect_updated_deals_data(self, posts_hrefs: list[dict[str, str]]):
        selenium_helper = SeleniumHelp()
        updated_deals_data = []
        expired_deals = []
        deals_failed_to_proceed = []

        posts_hrefs_len = len(posts_hrefs)

        count = 0
        for item in posts_hrefs:
            deal_id = item['id']
            deal_href = item['href']

            try:
                elems = selenium_helper.open_page_and_return_elems(href=deal_href, params_array=[
                    {
                        'by_what': "class",
                        'value': "thread-price",
                        'attribute_name': "price"
                    },
                    {
                        'by_what': "class",
                        'value': "cept-vote-temp",
                        'attribute_name': "rating"
                    },
                    {
                        'by_what': "id",
                        'value': f"thread_details_{deal_id}",
                        'attribute_name': "main_container"
                    }
                ])
                sys.stdout.write(f"\rupdating recordings: {count + 1}/{posts_hrefs_len}\n")
                sys.stdout.flush()
                print("regular href: ", deal_href)
            except:
                print("exception href: ", deal_href)
                continue

            if None in elems:
                deals_failed_to_proceed.append(deal_href)
                continue

            deal_expired = False
            update_obj = {"id": deal_id}
            for elem in elems:
                if elem['attribute_name'] == 'price':
                    result = int(elem['elem'].text.replace("₽", "").replace(" ", ""))
                elif elem['attribute_name'] == "main_container":
                    container_classes = elem['elem'].get_attribute("class")

                    if "thread--expired" in container_classes:
                        expired_deals.append(deal_id)
                        deal_expired = True
                        break

                else:
                    result = elem['elem'].text
                    if result == "Новое":
                        result = '0°'

                update_obj[elem['attribute_name']] = result

            await asyncio.sleep(random.random() + 0.5)

            if deal_expired:
                continue

            updated_deals_data.append(update_obj)

            count += 1

        if count < len(posts_hrefs):

            with open("logs.txt", 'a') as logs:
                logs.write(f"Failed to gather data of some deals on {datetime.datetime.now()}\n")

            for href in deals_failed_to_proceed:
                print("failed href: ", href)

        print("\n")

        return {
            "updated-deals": updated_deals_data,
            "expired-deals": expired_deals
        }
