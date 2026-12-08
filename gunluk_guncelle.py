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
    "B365>2.5", "B365<2.5", "B365_KG_VAR", "B365_KG_YOK", "Extra5"
]

ANALIZ_HEADERS = [
    "LİG", "TARİH", "SAAT", "EV SAHİBİ", "DEPLASMAN", "İY SKOR", "MS SKOR",
    "MS 1", "MS X", "MS 2", "2.5 ÜST ORAN", "2.5 ALT ORAN",
    "3.5 ÜST ORAN", "3.5 ALT ORAN", "KG VAR ORAN", "KG YOK ORAN",
    "İY 1.5 ÜST", "2.5 ÜST", "3.5 ÜST", "KG VAR"
]


class RateLimitError(Exception):
    pass


def fmt_odd(val):
    if val is None or val == "":
        return ""
    try:
        return f"{float(val):.2f}".replace(".", ",")
    except (ValueError, TypeError):
        return ""


def evet_hayir(cond: bool) -> str:
    return "EVET" if cond else "HAYIR"


def load_existing_keys(path: str, div_col: str, date_col: str, home_col: str, away_col: str) -> set:
    keys = set()
    if not os.path.exists(path):
        return keys
    with open(path, "r", newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f, delimiter=";")
        for row in reader:
            k = (
                (row.get(div_col) or "").strip(),
                (row.get(date_col) or "").strip(),
                (row.get(home_col) or "").strip(),
                (row.get(away_col) or "").strip(),
            )
            keys.add(k)
    return keys


def append_rows(path: str, headers: list, new_rows: list):
    if not new_rows:
        return
    file_exists = os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=headers, delimiter=";")
        if not file_exists:
            writer.writeheader()
        writer.writerows(new_rows)


def get_odds_for_fixture(fixture_id: int) -> dict:
    odds_out = {
        "ms_1": "", "ms_x": "", "ms_2": "",
        "over_25": "", "under_25": "",
        "over_35": "", "under_35": "",
        "btts_yes": "", "btts_no": ""
    }
    for endpoint in ("odds", "odds/live"):
        try:
            resp = requests.get(
                f"{BASE_URL}/{endpoint}",
                headers=HEADERS,
                params={"fixture": fixture_id},
                timeout=30
            )
            if resp.status_code == 429:
                raise RateLimitError("Oran sorgusunda 429 Too Many Requests alındı.")
            if resp.status_code != 200:
                continue
            data = resp.json().get("response", [])
            if not data:
                continue

            bookmakers = data[0].get("bookmakers", [])
            ordered_bms = sorted(bookmakers, key=lambda b: 0 if b.get("id") == 8 else 1)

            for bm in ordered_bms:
                for bet in bm.get("bets", []):
                    bname = (bet.get("name") or "").lower()
                    for v in bet.get("values", []):
                        val_name = str(v.get("value", "")).lower()
                        odd = v.get("odd")

                        if bname in ("match winner", "home/away"):
                            if val_name in ("home", "1") and not odds_out["ms_1"]:
                                odds_out["ms_1"] = odd
                            elif val_name in ("draw", "x") and not odds_out["ms_x"]:
                                odds_out["ms_x"] = odd
                            elif val_name in ("away", "2") and not odds_out["ms_2"]:
                                odds_out["ms_2"] = odd

                        elif "goals over/under" in bname or bname == "over/under":
                            if val_name == "over 2.5" and not odds_out["over_25"]:
                                odds_out["over_25"] = odd
                            elif val_name == "under 2.5" and not odds_out["under_25"]:
                                odds_out["under_25"] = odd
                            elif val_name == "over 3.5" and not odds_out["over_35"]:
                                odds_out["over_35"] = odd
                            elif val_name == "under 3.5" and not odds_out["under_35"]:
                                odds_out["under_35"] = odd

                        elif "both teams score" in bname:
                            if val_name == "yes" and not odds_out["btts_yes"]:
                                odds_out["btts_yes"] = odd
                            elif val_name == "no" and not odds_out["btts_no"]:
                                odds_out["btts_no"] = odd

                if any(odds_out.values()):
                    break

            if any(odds_out.values()):
                return odds_out
        except RateLimitError:
            raise
        except Exception:
            continue
    return odds_out


def build_rows(item: dict, existing_keys: set):
    lid = item.get("league", {}).get("id")
    if lid not in LEAGUE_MAP:
        return None

    status = item.get("fixture", {}).get("status", {}).get("short")
    if status not in ("FT", "AET", "PEN"):
        return None

    fix_id = item.get("fixture", {}).get("id")
    dt_iso = item.get("fixture", {}).get("date", "")
    dt_obj = datetime.fromisoformat(dt_iso.replace("Z", "+00:00"))
    tarih = dt_obj.strftime("%d/%m/%y")
    saat = dt_obj.strftime("%H:%M")

    home = (item.get("teams", {}).get("home", {}).get("name") or "").strip()
    away = (item.get("teams", {}).get("away", {}).get("name") or "").strip()
    div_code = LEAGUE_MAP[lid]

    key = (div_code, tarih, home, away)
    if key in existing_keys:
        return None

    ht_h = item.get("score", {}).get("halftime", {}).get("home")
    ht_a = item.get("score", {}).get("halftime", {}).get("away")
    ft_h = item.get("goals", {}).get("home")
    ft_a = item.get("goals", {}).get("away")

    if None in (ht_h, ht_a, ft_h, ft_a):
        return None

    odds = get_odds_for_fixture(fix_id)
    time.sleep(0.25)

    ham_row = {
        "Date": tarih,
        "Div": div_code,
        "HomeTeam": home,
        "AwayTeam": away,
        "HTHG": ht_h,
        "HTAG": ht_a,
        "FTHG": ft_h,
        "FTAG": ft_a,
        "B365H": fmt_odd(odds["ms_1"]),
        "B365D": fmt_odd(odds["ms_x"]),
        "B365A": fmt_odd(odds["ms_2"]),
        "B365>3.5": fmt_odd(odds["over_35"]),
        "B365<3.5": fmt_odd(odds["under_35"]),
        "B365>2.5": fmt_odd(odds["over_25"]),
        "B365<2.5": fmt_odd(odds["under_25"]),
        "B365_KG_VAR": fmt_odd(odds["btts_yes"]),
        "B365_KG_YOK": fmt_odd(odds["btts_no"]),
        "Extra5": ""
    }

    analiz_row = {
        "LİG": div_code,
        "TARİH": tarih,
        "SAAT": saat,
        "EV SAHİBİ": home,
        "DEPLASMAN": away,
        "İY SKOR": f"{ht_h}-{ht_a}",
        "MS SKOR": f"{ft_h}-{ft_a}",
        "MS 1": fmt_odd(odds["ms_1"]),
        "MS X": fmt_odd(odds["ms_x"]),
        "MS 2": fmt_odd(odds["ms_2"]),
        "2.5 ÜST ORAN": fmt_odd(odds["over_25"]),
        "2.5 ALT ORAN": fmt_odd(odds["under_25"]),
        "3.5 ÜST ORAN": fmt_odd(odds["over_35"]),
        "3.5 ALT ORAN": fmt_odd(odds["under_35"]),
        "KG VAR ORAN": fmt_odd(odds["btts_yes"]),
        "KG YOK ORAN": fmt_odd(odds["btts_no"]),
        "İY 1.5 ÜST": evet_hayir((ht_h + ht_a) > 1.5),
        "2.5 ÜST": evet_hayir((ft_h + ft_a) > 2.5),
        "3.5 ÜST": evet_hayir((ft_h + ft_a) > 3.5),
        "KG VAR": evet_hayir((ft_h > 0) and (ft_a > 0)),
    }

    existing_keys.add(key)
    return ham_row, analiz_row


if __name__ == "__main__":
    if not API_KEY:
        print("HATA: API_SPORTS_KEY ortam değişkeni tanımlı değil.")
        raise SystemExit(1)

    env_date = os.getenv("TARGET_DATE", "").strip()
    if env_date:
        dates = [env_date]
    else:
        now_utc = datetime.now(timezone.utc)
        dates = [
            (now_utc - timedelta(days=1)).strftime("%Y-%m-%d"),
            now_utc.strftime("%Y-%m-%d"),
        ]

    existing_keys = load_existing_keys(ANALIZ_FILE, "LİG", "TARİH", "EV SAHİBİ", "DEPLASMAN")
    total_added = 0

    for idx, d_str in enumerate(dates):
        if idx > 0:
            time.sleep(2)

        try:
            resp = requests.get(f"{BASE_URL}/fixtures", headers=HEADERS, params={"date": d_str}, timeout=30)
            if resp.status_code == 429:
                print(f"UYARI: {d_str} için 429 Too Many Requests alındı; şu ana kadarki veriler korunuyor.")
                break
            resp.raise_for_status()
            items = resp.json().get("response", [])

            day_ham = []
            day_analiz = []
            for it in items:
                res = build_rows(it, existing_keys)
                if res:
                    h_row, a_row = res
                    day_ham.append(h_row)
                    day_analiz.append(a_row)

            append_rows(HAM_VERI_FILE, HAM_VERI_HEADERS, day_ham)
            append_rows(ANALIZ_FILE, ANALIZ_HEADERS, day_analiz)
            total_added += len(day_analiz)
            print(f"Tarih: {d_str} | Eklenen yeni maç: {len(day_analiz)}")

        except RateLimitError:
            print(f"UYARI: {d_str} sırasında oran/istek sınırına (429) takılındı; o ana kadarki veriler kaydedildi.")
            break

    print(f"Toplam yeni satır eklendi: {total_added}")
