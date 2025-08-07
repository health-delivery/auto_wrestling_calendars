'''
Filename: c:\Users\Ryan\Documents\Python Projects\auto_calendars\auto_calendars\stardom_cal.py
Path: c:\Users\Ryan\Documents\Python Projects\auto_calendars\auto_calendars
Created Date: Thursday, April 17th 2025, 12:10:00 am
Author: Ryan Mai

Copyright (c) 2025 Your Company
'''

from datetime import datetime, timedelta
import json
from bs4 import BeautifulSoup
import pytz
import requests
import yaml

from pytz import timezone
from wrestle_universe_cal import add_events_to_gcal
import logging
from dateutil.relativedelta import relativedelta

logger = logging.getLogger(__name__)
jp_tz = pytz.timezone("Asia/Tokyo")


def scrape_events(config, month_str):
    response = requests.get(f"https://wwr-stardom.com/schedule/?ym={month_str}")
    soup = BeautifulSoup(response.content, "html.parser")
    events = soup.find_all(class_="info_box")

    parsed_events = []
    for event in events:
        title = event.find(class_="title").text.strip()
        date = datetime.strptime(
            event.find(class_="date").text.split(" ")[0], "%Y.%m.%d"
        )
        location = event.find(class_="place").text
        event_url = [
            _["href"] for _ in event.find_all(class_="btn") if "event" in _["href"]
        ]
        schedule_url = [
            _["href"] for _ in event.find_all(class_="btn") if "schedule" in _["href"]
        ]
        description = ""
        if schedule_url:
            try:
                # the event page does not contain the start time, but the schedule page does
                schedule_page = BeautifulSoup(
                    requests.get(schedule_url[0]).content, "html.parser"
                )
                opening_time_row = schedule_page.find_all(text="本戦開始時間")
                time = (
                    opening_time_row[0]
                    .parent.parent.parent.findChild(class_="time")
                    .text
                )
                date = datetime.combine(
                    date.date(), datetime.strptime(time, "%H:%M").time()
                )
                date = jp_tz.localize(date)

            except IndexError:
                logger.error(f"Couldn't find opening time for {schedule_url}")

        if event_url:
            event_page = BeautifulSoup(
                requests.get(event_url[0]).content, "html.parser"
            )
            matches = event_page.find_all(class_="match_wrap")
            if matches:
                for match in matches:
                    match_name = match.find(class_="sub_content_title1").text
                    try:
                        match_name = ja_en_dict[match_name]
                    except KeyError:
                        pass
                    try:
                        left_side = ", ".join(
                            [
                                (
                                    ja_en_dict[_.text]
                                    if _.text in ja_en_dict.keys()
                                    else _.text
                                )
                                for _ in match.find(class_="leftside").find_all(
                                    class_="name"
                                )
                            ]
                        )
                        right_side = ", ".join(
                            [
                                (
                                    ja_en_dict[_.text]
                                    if _.text in ja_en_dict.keys()
                                    else _.text
                                )
                                for _ in match.find(class_="rightside").find_all(
                                    class_="name"
                                )
                            ]
                        )
                        wrestlers = left_side + " vs " + right_side
                    except AttributeError:
                        # this occurs when there is a 3+ way match
                        wrestlers = " vs ".join(
                            [
                                (
                                    ja_en_dict[_.text]
                                    if _.text in ja_en_dict.keys()
                                    else _.text


                                )
                                for _ in match.find(
                                    class_="match_block_column"
                                ).find_all(class_="name")
                            ]
                        )

                    description += "\n".join([match_name, wrestlers]) + "\n"
            else:
                logger.info(f"No description available for {title}")
        else:
            logger.info("No schedule page to scrape info from")

        parsed_events.append(
            {
                "displayName": title,
                "startTime": date,
                "location": location,
                "description": description,
                "promotion": "stardom",
            }
        )

    return parsed_events


def main(config):
    month_to_scrape = datetime.now()
    events = []
    for _ in range(config["stardom"]["months_to_scrape"]):
        month_str = month_to_scrape.strftime("%Y%m")
        events += scrape_events(config, month_str)
        month_to_scrape = month_to_scrape + relativedelta(months=1)
    add_events_to_gcal(events, config)


if __name__ == "__main__":
    ja_en_dict = json.load(
        open("./auto_calendars/ja_en_trans_dict.json", encoding="utf8")
    )
    with open("configs.yaml") as f:
        config = yaml.safe_load(f)
        config["wrestle_calendar"]["credentials_path"] = config["credentials_path"]
        config = config["wrestle_calendar"]
    main(config)
