import datetime
import json

import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
import psycopg2.errors


class DatabaseWork:

    def __init__(self):
        try:
            with open("Config/config.json", 'r') as config:
                config_data = json.load(config)
                self.database_config = config_data['database_config']

            self.__initialize_database_if_not_exists()

            self.database_connection = psycopg2.connect(
                host=self.database_config["host"],
                port=self.database_config["port"],
                database=self.database_config["database"],
                user=self.database_config["user"],
                password=self.database_config["password"]
            )
        except FileNotFoundError:
            message = f"{datetime.datetime.now()}: failed to get database config\n"

            with open("logs.txt", 'a') as logs:
                logs.write(message)

    def __del__(self):
        if self.database_connection:
            self.database_connection.close()

    def add_deals_data_to_database(self, deals_data_dictionary: dict[int, dict[str, dict[str, str]]]):

        query = f'SELECT "Id" FROM "MainPostInfo"'

        main_data_database_ids = self.__perform_r_operation_database(query, True)
        main_data_database_ids_list = [str(row[0]) for row in main_data_database_ids]

        count = 0
        try:
            query_main = f'INSERT INTO "MainPostInfo"("Price", "ImgHref", "PostTitle",' \
                    f' "PostHref", "Id", "CategoryId", "CategoryName", "CreateDateTime") VALUES '
            query_details = f'INSERT INTO "DetailsPostInfo"("MainInfoRecordId", "MarketPlaceName",' \
                            f' "MarketPlacePageHref", "Rating") VALUES '

            for item in deals_data_dictionary.values():
                main_id = item['main']['id']

                if main_id in main_data_database_ids_list or item['details'] is None:
                    continue

                def form_query(query, values):
                    for value in values:
                        query += f"'{value}', "
                    return query[:len(query) - 2] + "),"

                '''Main query'''
                query_main += "("
                query_main = form_query(query_main, item['main'].values())

                '''Details query'''
                query_details += f"('{item['main']['id']}', "
                sorted_details = {key: item['details'][key] for key in sorted(item['details'])}
                query_details = form_query(query_details, sorted_details.values())

                count += 1

            final_query = query_main[:len(query_main) - 1] + ";" + query_details[:len(query_details) - 1] + ";"

            with open("logs.txt", 'a') as logs:
                logs.write(f"Database insert completed, elements inserted : {count}\n")

            if count > 0:
                self.__perform_cud_operation_database(final_query)
                return True

            return False

        except psycopg2.errors.UndefinedTable or psycopg2.errors.UniqueViolation:
            with open("logs.txt", 'a') as logs:
                logs.write(f"Some exception occured on insert\n")

    def get_posts_hrefs_from_database(self):
        query = 'SELECT "PostHref", "Id" FROM "MainPostInfo" WHERE "DiscountStillValid" = True'

        posts_hrefs_cort = self.__perform_r_operation_database(query, True)

        posts_hrefs_cort_list = [{'href': row[0], 'id': row[1]} for row in posts_hrefs_cort]

        return posts_hrefs_cort_list

    def get_active_categories_to_fetch(self):
        query = 'SELECT "Url", "Id", "Name" FROM "Categories" WHERE "IsScrapping" = True'

        categories_cort = self.__perform_r_operation_database(query, True)

        categories_list = [{'href': row[0], 'id': row[1], 'name': row[2]} for row in categories_cort]

        return categories_list

    def update_deals(self, updated_deals_data):
        try:
            for deal in updated_deals_data:
                self.__perform_cud_operation_database(f"""
                UPDATE "MainPostInfo" SET "Price" = {int(deal['price'])} WHERE "Id" = '{str(deal['id'])}'
                """)
                self.__perform_cud_operation_database(f"""
                UPDATE "DetailsPostInfo" SET "Rating" = '{str(deal['rating'])}' WHERE "MainInfoRecordId" = '{str(deal['id'])}'
                """)
            print("finished updating deals")
            return True
        except psycopg2.Error as e:
            print(e)

            with open("logs.txt", 'a') as logs:
                logs.write("Error occured while deals update")

            return False

    def update_deals_valid_status(self, expired_deals_ids_list: list[str]):
        str_list = str(expired_deals_ids_list)

        complete_list = '(' + str_list[1:-1] + ')'

        query = f'UPDATE "MainPostInfo" ' \
                'SET "DiscountStillValid" = False ' \
                f'WHERE "Id" in {complete_list}'

        print('some deals got expired')

        self.__perform_cud_operation_database(query)

    def __perform_cud_operation_database(self, query):
        cursor = self.database_connection.cursor()

        cursor.execute(query)
        self.database_connection.commit()

        cursor.close()

    def __perform_r_operation_database(self, query: str, take_all: bool):
        """
        r is read (part of crud operations)
        """

        cursor = self.database_connection.cursor()

        cursor.execute(query)
        self.database_connection.commit()

        if take_all:
            query_result = cursor.fetchall()
        else:
            query_result = cursor.fetchone()

        cursor.close()

        return query_result

    def __complete_cud_operation(self, connection, cursor):
        connection.commit()
        cursor.close()
        connection.close()

    def __initialize_database_if_not_exists(self):
        database_name = self.database_config['database']

        temp_connection = psycopg2.connect(
                host=self.database_config["host"],
                port=self.database_config["port"],
                database="database",
                user=self.database_config["user"],
                password=self.database_config["password"]
            )
        temp_connection.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cursor = temp_connection.cursor()

        cursor.execute(f"SELECT * FROM pg_catalog.pg_database WHERE datname='{database_name}'")

        exists = cursor.fetchone()

        if not exists:
            cursor.execute(f'CREATE DATABASE "{database_name}";')

            self.__complete_cud_operation(temp_connection, cursor)

            temp_connection = psycopg2.connect(
                host=self.database_config["host"],
                port=self.database_config["port"],
                database=database_name,
                user=self.database_config["user"],
                password=self.database_config["password"]
            )
            cursor = temp_connection.cursor()

            cursor.execute(f'CREATE TABLE "Categories"('
                           f'"Id" TEXT PRIMARY KEY,'
                           f'"Url" TEXT NOT NULL,'
                           f'"Name" TEXT NOT NULL,'
                           f'"IsScrapping" BOOLEAN DEFAULT FALSE NOT NULL'
                           f');'
                           f'CREATE TABLE "MainPostInfo"('
                           f'"Id" TEXT PRIMARY KEY,'
                           f'"PostHref" TEXT,'
                           f'"Price" Double Precision,'
                           f'"PostTitle" TEXT,'
                           f'"ImgHref" TEXT,'
                           f'"CreateDateTime" timestamptz,'
                           f'"DiscountStillValid" BOOLEAN DEFAULT TRUE NOT NULL,'
                           f'"HotDeal" BOOLEAN default FALSE NOT NULL,'
                           f'"CategoryId" TEXT NOT NULL,'
                           f'"CategoryName" TEXT NOT NULL DEFAULT \'None\','
                           f'CONSTRAINT "UNIQUE_POST_HREF" UNIQUE("PostHref"),'
                           f'CONSTRAINT "CATEGORY_ID_FOREIGN" FOREIGN KEY("CategoryId") REFERENCES "Categories"("Id")'
                           f'ON UPDATE CASCADE ON DELETE CASCADE'
                           f');'
                           f'CREATE INDEX "PrimaryIndex" ON "MainPostInfo"("Id");'
                           f'CREATE TABLE "DetailsPostInfo"('
                           f'"MainInfoRecordId" TEXT PRIMARY KEY,'
                           f'"MarketPlacePageHref" TEXT,'
                           f'"MarketPlaceName" TEXT,'
                           f'"Rating" TEXT,'
                           f'CONSTRAINT "UNIQUE_PAGE_HREF" UNIQUE("MarketPlacePageHref"),'
                           f'CONSTRAINT "MAIN_INFO_KEY" FOREIGN KEY("MainInfoRecordId") REFERENCES "MainPostInfo"("Id")'
                           f'ON DELETE CASCADE ON UPDATE CASCADE'
                           f');'
                           f'CREATE INDEX "ForeignIndex" ON "DetailsPostInfo"("MainInfoRecordId");'
                           f'CREATE OR REPLACE FUNCTION update_category_name()'
                           f'RETURNS TRIGGER AS $$'
                           f'BEGIN '
                           f'   UPDATE "MainPostInfo" '
                           f'   SET "CategoryName" = NEW."Name" '
                           f'   WHERE "CategoryId" = NEW."Id"; '
                           f'   RETURN NULL; '
                           f'END;'
                           f'$$ LANGUAGE plpgsql;'
                           f'CREATE TRIGGER UPDATE_CATEGORY_NAME '
                           f'AFTER UPDATE OF "Name" ON "Categories" '
                           f'FOR EACH ROW '
                           f'EXECUTE FUNCTION UPDATE_CATEGORY_NAME();')
            temp_connection.commit()

            with open("logs.txt", "a") as logs:
                logs.write(f"database {self.database_config['database']} was created on {datetime.datetime.now()}\n")
        else:
            print("database already exists")

        cursor.close()
        temp_connection.close()
