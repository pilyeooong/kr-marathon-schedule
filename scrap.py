import requests
import json
import os
import re
import argparse

from bs4 import BeautifulSoup
from datetime import datetime

from corrections import apply_corrections, misfiled_ids, misfiled_years, warn

# 현재 연도와 다음 연도를 동적으로 수집 (하드코딩 금지 — 연말/연초에 자동 롤오버)
_CURRENT_YEAR = datetime.now().year
TARGET_YEARS = [str(_CURRENT_YEAR), str(_CURRENT_YEAR + 1)]


def fetch_html(url, year):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    }
    form_data = {
        "syear_key": year,
    }
    response = requests.post(url, headers=headers, data=form_data)
    response.encoding = response.apparent_encoding
    return BeautifulSoup(response.text, "html.parser")

def parse_table(soup):
    tables = soup.find_all("table", {
        "width": "600",
        "border": "0",
        "bordercolor": "#000000",
        "cellpadding": "3",
        "cellspacing": "0"
    })
    
    return tables[1] if len(tables) > 1 else None

def extract_marathon_data(rows, year):
    marathon_data = []

    for row in rows:
        try:
            cols = row.find_all("td")
            if len(cols) < 4:
                continue

            fonts = cols[0].find_all("font")
            if not fonts:
                continue
            date = fonts[0].text.strip() if len(fonts) > 0 else None
            if not date:
                continue
            parts = date.split("/")
            month = int(parts[0]) if len(parts) > 0 and parts[0].isdigit() else None
            day = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else None
            day_of_week = fonts[1].text.strip("()") if len(fonts) > 1 else None

            event_name_link = cols[1].find("a")
            event_name = event_name_link.text.strip() if event_name_link else None
            if not event_name:
                continue

            event_id = None
            if event_name_link and event_name_link.get("href"):
                href = event_name_link.get("href")
                match = re.search(r"'view\.php\?no=(\d+)'", href)
                if match:
                    event_id = match.group(1)

            name_fonts = cols[1].find_all("font")
            tags_text = name_fonts[1].text.strip() if len(name_fonts) > 1 else ""
            tags = [tag.strip() for tag in tags_text.split(",")] if tags_text else []

            location_div = cols[2].find("div")
            location = location_div.text.strip() if location_div else ""

            organizer_el = cols[3].find("div", align="right")
            organizer_div = organizer_el.text.strip() if organizer_el else ""

            if "☎" in organizer_div:
                organizer_text, phone = organizer_div.split("☎", 1)
                phone = phone.strip()
            else:
                organizer_text = organizer_div.strip()
                phone = None

            organizer = [org.strip() for org in organizer_text.split(",")] if organizer_text else []

            homepage = None
            home_img = cols[3].find("img", src=lambda s: s and "home.gif" in s)
            if home_img and home_img.parent and home_img.parent.name == "a":
                href = home_img.parent.get("href", "")
                if href and not href.startswith("javascript:"):
                    homepage = href

            email = None
            email_img = cols[3].find("img", src=lambda s: s and "email.gif" in s)
            if email_img and email_img.parent and email_img.parent.name == "a":
                href = email_img.parent.get("href", "")
                mail_match = re.search(r"mail_url=([^'\"&]+)", href)
                if mail_match:
                    email = mail_match.group(1)

            data = {
                "year": year,
                "date": date,
                "month": month,
                "day": day,
                "day_of_week": day_of_week,
                "event_name": event_name,
                "tags": tags,
                "location": location,
                "organizer": organizer,
                "phone": phone
            }
            if event_id:
                data["event_id"] = event_id
            if homepage:
                data["homepage"] = homepage
            if email:
                data["email"] = email

            marathon_data.append(data)
        except Exception as e:
            # 한 행의 파싱 실패가 해당 연도 전체 수집을 중단시키지 않도록 격리
            print(f"행 파싱 실패, 건너뜀: {e}")
            continue

    return marathon_data

def fetch_detail_data(event_id, headers):
    """상세 페이지에서 GPS 좌표, 지도주소, 지역 추출"""
    url = f"http://www.roadrun.co.kr/schedule/view.php?no={event_id}"
    try:
        import time
        time.sleep(0.5)
        response = requests.get(url, headers=headers, verify=False, timeout=10)
        response.encoding = response.apparent_encoding
        soup = BeautifulSoup(response.text, "html.parser")

        detail = {}

        # 테이블에서 상세 정보 추출
        for table in soup.find_all("table"):
            for row in table.find_all("tr"):
                cells = row.find_all("td")
                if len(cells) >= 2:
                    header = cells[0].get_text(strip=True)
                    value = cells[1].get_text(strip=True)
                    if "대표자" in header:
                        detail["representative"] = value
                    elif "대회일시" in header:
                        time_match = re.search(r"출발시간[:\s]*([\d:]+)", value)
                        if time_match:
                            detail["start_time"] = time_match.group(1)
                    elif "접수기간" in header:
                        detail["registration_period"] = value
                    elif "대회지역" in header:
                        detail["region"] = value
                    elif "대회장소" in header:
                        # 실제 대회 장소(예: "신정교하부육상트랙구장"). 이전엔 빈 "대회장" 헤더를 읽어 항상 누락됐음
                        if value:
                            detail["venue_detail"] = value
                    elif "기타소개" in header:
                        detail["description"] = value

        # GPS 좌표 및 지도 주소 추출 (Naver Maps JS)
        scripts = soup.find_all("script")
        for script in scripts:
            text = script.string or ""
            coord_match = re.search(r"naver\.maps\.LatLng\(\s*([\d.]+)\s*,\s*([\d.]+)\s*\)", text)
            if coord_match:
                detail["latitude"] = float(coord_match.group(1))
                detail["longitude"] = float(coord_match.group(2))

            if "contentString" in text:
                parts = re.findall(r"'([^']*)'", text[text.index("contentString"):text.index(".join")] if ".join" in text else "")
                addr_text = re.sub(r"<[^>]+>", "", "".join(parts)).strip()
                if addr_text:
                    detail["map_address"] = addr_text

        return detail
    except Exception as e:
        print(f"Error fetching detail for event {event_id}: {e}")
        return {}


def load_last_year(data):
    """지난해 마지막 수집(연도별 파일)을 읽는다. 지난해 목록은 다시 수집하지 않는다.

    올해로 옮겨진 대회처럼 data에 같은 번호가 있으면 data 쪽을 쓴다.
    """
    last_year = int(TARGET_YEARS[0]) - 1
    path = os.path.join("marathon_data", f"{last_year}_latest-marathon-schedule.json")
    try:
        with open(path, encoding="utf-8") as file:
            events = json.load(file)
    except (OSError, ValueError) as e:
        warn(f"지난해 자료를 읽지 못해 올해 자료만 저장함: {e}")
        return []
    ids = {e.get("event_id") for e in data if e.get("event_id")}
    return [e for e in events if e.get("event_id") not in ids]


def lost_most(path, events):
    """이번 수집이 저장된 연도별 파일보다 대회나 상세 정보가 절반 넘게 줄었으면 True.

    목록이나 상세 페이지를 거의 못 읽은 날의 결과가 지난해 자료로 굳는 일을 막는다.
    """
    try:
        with open(path, encoding="utf-8") as file:
            saved = json.load(file)
    except (OSError, ValueError):
        return False
    return any(
        sum(map(has, events)) * 2 < sum(map(has, saved))
        for has in (lambda e: True, lambda e: bool(e.get("region")))
    )


def save_json(data, last_year_data):
    """전체 파일에는 지난해 대회까지, 연도별 파일에는 이번에 수집한 대회만 쓴다."""
    everything = last_year_data + data
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    filename = f"{timestamp}-marathon-schedule.json"

    save_folder = "marathon_data"
    os.makedirs(save_folder, exist_ok=True)

    filepath = os.path.join(save_folder, filename)
    latest_filepath = os.path.join(save_folder, "latest-marathon-schedule.json")

    with open(filepath, "w", encoding="utf-8") as file:
        json.dump(everything, file, ensure_ascii=False, indent=4)

    with open(latest_filepath, "w", encoding="utf-8") as latest_file:
        json.dump(everything, latest_file, ensure_ascii=False, indent=4)

    # 연도별 latest 파일 저장
    year_groups = {}
    for event in data:
        year = event.get("year")
        # 지난해 파일은 전체 파일의 원본이라 몇 건으로 덮어쓰지 않는다
        if year not in TARGET_YEARS:
            continue
        if year not in year_groups:
            year_groups[year] = []
        year_groups[year].append(event)

    for year, year_data in year_groups.items():
        year_filepath = os.path.join(save_folder, f"{year}_latest-marathon-schedule.json")
        if lost_most(year_filepath, year_data):
            warn(f"{year}년 수집이 저장된 자료보다 절반 넘게 줄어 연도별 파일은 그대로 둠")
            continue
        with open(year_filepath, "w", encoding="utf-8") as f:
            json.dump(year_data, f, ensure_ascii=False, indent=4)

def main():
    parser = argparse.ArgumentParser(description="마라톤 대회 일정 크롤러")
    parser.add_argument("--no-detail", action="store_true",
                        help="상세 페이지 크롤링을 건너뛰고 리스트 페이지만 수집")
    args = parser.parse_args()

    url = "http://www.roadrun.co.kr/schedule/list.php"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    }
    all_marathon_data = []

    for year in TARGET_YEARS:
        soup = fetch_html(url, year)
        table = parse_table(soup)

        if not table:
            print(f"{year}년 테이블을 찾을 수 없습니다.")
            continue

        rows = table.find_all("tr")
        year_data = extract_marathon_data(rows, year)
        all_marathon_data.extend(year_data)
        print(f"{year}년: {len(year_data)}개 대회 수집")

    # 지난해 목록에 잘못 실린 올해 대회는 그 대회만 가져온다
    for year in misfiled_years(TARGET_YEARS):
        ids = misfiled_ids(year, TARGET_YEARS) - {e.get("event_id") for e in all_marathon_data}
        try:
            rows = parse_table(fetch_html(url, year)).find_all("tr")
            found = [e for e in extract_marathon_data(rows, year) if e.get("event_id") in ids]
        except Exception as e:
            # 몇 건 때문에 올해 자료 전체를 버리지 않는다
            warn(f"{year}년 목록에 잘못 실린 대회를 읽지 못함: {e}")
            continue
        all_marathon_data.extend(found)
        print(f"{year}년 목록에 잘못 실린 대회: {len(found)}개 수집")

    if not args.no_detail:
        print("상세 페이지 크롤링 시작...")
        for i, event in enumerate(all_marathon_data):
            event_id = event.get("event_id")
            if event_id:
                detail = fetch_detail_data(event_id, headers)
                event.update(detail)
                if (i + 1) % 10 == 0:
                    print(f"  {i + 1}/{len(all_marathon_data)} 처리 완료")
        print("상세 페이지 크롤링 완료")

    apply_corrections(all_marathon_data)

    if all_marathon_data:
        all_marathon_data.sort(key=lambda x: (x["year"], x["month"], x["day"]))
        last_year_data = load_last_year(all_marathon_data)
        save_json(all_marathon_data, last_year_data)
        print(f"총 {len(all_marathon_data)}개 대회와 지난해 대회 {len(last_year_data)}개 저장 완료")

if __name__ == "__main__":
    main()
