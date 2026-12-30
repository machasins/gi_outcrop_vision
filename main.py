import glob
import time
import json
import gspread
import keyboard
import numpy as np
import pyautogui as gui
from pathlib import Path
from os.path import isfile
from datetime import datetime
from playsound3 import playsound as ps
from gspread.utils import rowcol_to_a1 as a1
from gspread.utils import ValueRenderOption, ValueInputOption

from fast_match import FastImageFinderParallel as fifp

KEYS = {
    "num 2" : 80,
    "num 5" : 76,
    "num 6" : 77,
    "num 9" : 73
}

region_offset = {
    "M" : 0,
    "L" : 1,
    "I" : 2,
    "S" : 3,
    "F" : 4,
    "N" : 5,
    "K" : 6,
    "Z" : 7,
}

region_name = {v: k for k, v in region_offset.items()}

MAX_WORKERS = 20
DEBUG = True

current_region: int = 0
screenshot_list: dict[int, ] = {}
screenshot_list: dict[int, ] = {}
template_finders: list[fifp] = []
template_finders: list[fifp] = []

def clamp(n: float, minimum: float, maximum: float):
    return min(max(n, minimum), maximum)

def play(filename: str):
    ps(filename, block=False)

def save_debug_screenshot(screenshot, filename: str, timestamp: datetime):
    timestamp = timestamp.strftime("%Y%m%d_%H%M%S")

    debug_dir = Path("debug")
    debug_dir.mkdir(exist_ok=True)

    path = debug_dir / f"{timestamp}_{filename}.png"
    screenshot.save(path)

def connect_to_sheets():
    if not isfile("key.json"):
        print("File \"key.json\" does not exist. Please create the file with your Google Sheets credentials.")
        exit(1)
    # Authenticate Google Sheets API
    client = gspread.service_account("key.json")
    for i in range(5):
        try:
            ws = client.open_by_key(config["sheet_id"])
            return ws.worksheet("DataEntry")
        except:
            print(f"[{ i }] There are issues with retrieving the sheet, please wait...")
            time.sleep(5)
    print("The sheet ID in the config is not valid with your account.")
    exit(1)

def setup_template_finders():
    for n in region_offset.keys():
        template_finders.append(fifp(glob.glob("./outcrops/" + n + "*.png") + glob.glob("./leylines_specific/" + n + "*.png"), threshold=0.915, max_workers=MAX_WORKERS, DEBUG=DEBUG))

def read_config():
    with open("config.json") as file:
        config = json.load(file)
        return config

def switch_nation():
    global current_region
    current_region = (current_region + 1) % (max(region_offset.values()) + 1)
    play("./sounds/" + region_name[current_region] + ".wav")

def calc():
    timestamp = datetime.now()
    template_results: list[str] = []
    for i, n in region_name.items():
        if i in screenshot_list or i in screenshot_list:
            play("./sounds/" + n + ".wav")
        if i in screenshot_list:
            for j, s in enumerate(screenshot_list[i]):
                res, annotated = template_finders[i].find_matches(s)
                template_results.extend(res)
                if DEBUG:
                    if annotated is not None:
                        save_debug_screenshot(annotated, "A_" + n + "_" + chr(ord('a') + j), timestamp)
                    save_debug_screenshot(s, "O_" + n + "_" + chr(ord('a') + j), timestamp)
                
    play("./shoot.wav")
    
    updates: dict[tuple[int, int], (str, int)] = {}
    
    outcrop_results = [f.removeprefix("./outcrops\\") for f in template_results if f.startswith("./outcrops\\")]
    leyline_results = [f.removeprefix("./leylines_specific\\") for f in template_results if f.startswith("./leylines_specific\\")]
    
    for name in outcrop_results:
        section_end = name.index("_")
        index = int("".join(filter(str.isdigit, name[section_end + 1:name.index(".")])))
        section = int(name[1:section_end:]) - 1
        region = name[0]
        row = (region_offset[region] + 1) * 3
        col = (sum(config[region][:section])) + index
        updates[(row, col)] = "1"
        
    for name in leyline_results:
        index = int("".join(filter(str.isdigit, name[:name.index(".")])))
        region = name[0]
        row = (region_offset[region] + 1) * 3
        col = config["leyline_offset"] + index
        color = name[1]
        updates[(row, col)] = color
    
    unique_rows = list(set([r for r, _ in updates.keys()]))
    max_col = max([coord[1] for coord in updates.keys()])
    
    ranges = [f"{ a1(r, 1) }:{ a1(r, max_col) }" for r in unique_rows]
    data: list[gspread.ValueRange] = sheet.batch_get(ranges, value_render_option=ValueRenderOption.unformatted)
    for (r, c), value in updates.items():
        if not data[unique_rows.index(r)] or not data[unique_rows.index(r)][0]:
            data[unique_rows.index(r)] = [[]]
        if len(data[unique_rows.index(r)][0]) < max_col:
            data[unique_rows.index(r)][0].extend([None]*(max_col - len(data[unique_rows.index(r)][0])))
            data[unique_rows.index(r)][0] = [None if d == "" else d for d in data[unique_rows.index(r)][0]]
        if data[unique_rows.index(r)][0][c - 1] is None:
            data[unique_rows.index(r)][0][c - 1] = value
    sheet.batch_update([{ "range" : r, "values" : data[i] } for i, r in enumerate(ranges)], value_input_option=ValueInputOption.user_entered)
    
    play("./success.wav")
    
    #subprocess.run(abspath(config["leyline_autofill_file_location"]), cwd=abspath(config["leyline_autofill_file_location"] + "/.."))

def find_template():
    global current_region
    if not current_region in screenshot_list:
        screenshot_list[current_region] = []
    screenshot_list[current_region].append(gui.screenshot())
    play("./shoot.wav")

config = read_config()
setup_template_finders()
sheet = connect_to_sheets()

play("./sounds/M.wav")

keyboard.add_hotkey(KEYS['num 2'], calc)
keyboard.add_hotkey(KEYS['num 5'], find_template)
keyboard.add_hotkey(KEYS['num 6'], switch_nation)
keyboard.wait(KEYS['num 9']) 