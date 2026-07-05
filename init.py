import asyncio
from pprint import pprint
from DatabaseWorker import DatabaseWork

from ScrapperMain import Scrapper


async def main(database_worker: DatabaseWork, scrapper: Scrapper, lock: asyncio.Lock):
    fetch_task = asyncio.create_task(run_fetch_deals_data_and_store(database_worker, scrapper, lock))
    control_task = asyncio.create_task(run_control_status(database_worker, lock))

    await asyncio.gather(fetch_task, control_task)


async def control_status(database_worker: DatabaseWork):
    hrefs = database_worker.get_posts_hrefs_from_database()
    '''expired_deals = await scrapper.get_expired_deals_ids_list(hrefs)
    if len(expired_deals) > 0:
        database_worker.update_deals_valid_status(expired_deals)'''

    #print("completed status check")

    updated_deals = await scrapper.collect_updated_deals_data(hrefs)
    if len(updated_deals['updated-deals']) > 0:
        database_worker.update_deals(updated_deals['updated-deals'])

    if len(updated_deals['expired-deals']) > 0:
        database_worker.update_deals_valid_status(updated_deals['expired-deals'])

    print("completed update procedure")


async def fetch_deals_data_and_store(database_worker: DatabaseWork, scrapper: Scrapper):
    categories = database_worker.get_active_categories_to_fetch()

    for category in categories:
        category_href = category['href']
        category_id = category['id']
        category_name = category['name']

        if "pepper" not in category_href:
            print("thats not pepper website")
            continue

        print(category_href)

        params = {
            "page": "1"
        }

        main_deals_data = await scrapper.collect_main_deals_data(params, category_href, category_id, category_name)
        print("main fetch complete")

        if main_deals_data is None:
            print(f"failed fetching deals data for resource: '{category_href}'")
            continue

        if len(main_deals_data) > 0:
            detailed_deals_data = await scrapper.collect_detailed_deals_data(main_deals_data)

            pprint(detailed_deals_data)
            insert_result = database_worker.add_deals_data_to_database(detailed_deals_data)

        if insert_result:
            try:
                await scrapper.send_insert_occured_notification()
            except:
                print('failed to send notification to target')
                with open("logs.txt", 'a') as logs:
                    logs.write("failed to send notification to target, target is not reachable")

    print("completed fetch")


async def run_control_status(database_worker: DatabaseWork, lock: asyncio.Lock):
    interval = 3600
    while True:
        if not lock.locked():
            await lock.acquire()
            print("checking status and data now")
            await control_status(database_worker)
            lock.release()
            await asyncio.sleep(interval)
        await asyncio.sleep(0.5)


async def run_fetch_deals_data_and_store(database_worker: DatabaseWork, scrapper: Scrapper, lock: asyncio.Lock):
    interval = 1500
    while True:
        if not lock.locked():
            await lock.acquire()
            print("fetching now")
            await fetch_deals_data_and_store(database_worker, scrapper)
            lock.release()
            await asyncio.sleep(interval)
        await asyncio.sleep(0.5)

if __name__ == "__main__":
    scrapper = Scrapper()
    database_worker = DatabaseWork()
    lock = asyncio.Lock()

    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main(database_worker, scrapper, lock))
