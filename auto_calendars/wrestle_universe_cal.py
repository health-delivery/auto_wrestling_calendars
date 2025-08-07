import requests

from gcsa.google_calendar import GoogleCalendar
from datetime import datetime
from pytz import timezone
import yaml
from gcsa.event import Event

import logging

logging.basicConfig(filename="wu_cal.log", filemode="a", level=logging.DEBUG)
logger = logging.getLogger(__name__)

# HOME_URL = "https://www.wrestle-universe.com/en/lives?labels=schedule"
# schedule_url = (
#     "https://api.wrestle-universe.com/v1/events?al=en&labels=schedule&pageSize=24"
# )


def get_events_list(config):
    schedule = requests.get(config["wrestle_universe_url"])
    events = schedule.json()["events"]
    # possible that not all will have start time I think
    # calendar = [(event["displayName"], datetime.fromtimestamp(event["startTime"]).astimezone(timezone("Asia/Tokyo")), event["description"], event["labels"]) for event in events]
    for event in events:
        event["startTime"] = datetime.fromtimestamp(event["startTime"]).astimezone(
            timezone("Asia/Tokyo")
        )
        event["location"] = event["labels"]["venue"]
        event["promotion"] = event["labels"].get("group", "UNK")
    return events


def get_cal_name_to_id_dict(cal):
    return {_.summary: _.id for _ in cal.get_calendar_list()}


def add_events_to_gcal(events_list, config):
    g_cal = GoogleCalendar(credentials_path=config["credentials_path"])
    cal_id = get_cal_name_to_id_dict(g_cal)[config["cal_name"]]
    existing_events = [
        _ for _ in g_cal.get_events(calendar_id=cal_id, time_min=datetime.now())
    ]
    for event in events_list:
        required_keys = {"displayName", "startTime", "location", "description"}
        if not required_keys.intersection(set(event.keys())) == required_keys:
            raise ValueError(f"Event must have keys containing {required_keys}")

        event_name = f"[{config[event['promotion']]['name']}] {event['displayName']}"
        event_matcher = event_name + event["startTime"].astimezone(
            timezone("US/Pacific")
        ).strftime("%Y%m%d")
        minutes_before_popup_reminder = (
            config[event["promotion"]]["reminder"]
            if "reminder" in config[event["promotion"]].keys()
            else None
        )
        if not (
            matched_existing_event := [
                e
                for e in existing_events
                if (e.summary or "")  # fills None with ""
                + e.start.astimezone(timezone("US/Pacific")).strftime("%Y%m%d")
                == event_matcher
            ]
        ):
            logger.info(f"Creating new event {event_name}")
            cal_event = Event(
                event_name,
                start=event["startTime"],
                location=event["location"],
                minutes_before_popup_reminder=(minutes_before_popup_reminder),
                description=event["description"],
            )
            g_cal.add_event(cal_event, calendar_id=cal_id)
        # # assuming at most one matched existing event (see the [0])
        elif event["description"] != matched_existing_event[0].description:
            logger.info(f"Updating description for {event_name}")
            matched_existing_event[0].description = event["description"]
            g_cal.update_event(matched_existing_event[0], calendar_id=cal_id)
        elif (
            minutes_before_popup_reminder is not None
            and not matched_existing_event[0].reminders
        ) or (
            matched_existing_event[0].reminders
            and (
                matched_existing_event[0].reminders[0].minutes_before_start
                != minutes_before_popup_reminder
            )
        ):
            logger.info(
                f"Updating reminder time for {event_name} from {matched_existing_event[0].minutes_before_popup_reminder if matched_existing_event[0].reminders else None} to {minutes_before_popup_reminder}"
            )
            matched_existing_event[0].add_popup_reminder(minutes_before_popup_reminder)
            g_cal.update_event(matched_existing_event[0], calendar_id=cal_id)


def main(config):
    events_list = get_events_list(config)
    add_events_to_gcal(events_list, config)


if __name__ == "__main__":
    with open("configs.yaml") as f:
        config = yaml.safe_load(f)
        config["wrestle_calendar"]["credentials_path"] = config["credentials_path"]
        config = config["wrestle_calendar"]
    main(config)
    print("done")
