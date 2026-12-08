import csv
import os
import time
from datetime import datetime, timedelta, timezone
import requests

API_KEY = os.getenv("API_SPORTS_KEY", "").strip()
BASE_URL = "https://v3.football.api-sports.io"
HEADERS = {"x-apisports-key": API_KEY}

HAM_VERI_FILE = "ham_veri.csv"
ANALIZ_FILE = "analiz.csv"

LEAGUE_MAP = {
    39: "E0", 40: "E1", 41: "E2", 42: "E3", 43: "EC",
    179: "SC0", 180: "SC1", 183: "SC2", 184: "SC3",
    78: "D1", 79: "D2",
    135: "I1", 136: "I2",
    140: "SP1", 141: "SP2",
    61: "F1", 62: "F2",
    88: "N1", 144: "B1", 94: "P1", 203: "T1", 197: "G1",
    128: "ARG", 218: "AUT", 71: "BRA", 169: "CHN", 119: "DNK",
    244: "FIN", 357: "IRL", 98: "JPN", 262: "MEX", 103: "NOR",
    106: "POL", 283: "ROU", 235: "RUS", 113: "SWE", 207: "SUI", 253: "USA"
}

HAM_VERI_HEADERS = [
    "Date", "Div", "HomeTeam", "AwayTeam", "HTHG", "HTAG", "FTHG", "FTAG",
    "B365H", "B365D", "B365A", "B365>3.5", "B365<3.5",
    "B365>2.5", "B365<2.5", "B365_KG_
