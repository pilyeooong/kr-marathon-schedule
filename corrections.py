"""원문(roadrun.co.kr)에 잘못 적힌 값을 바로잡고, 이상한 접수 기간을 걸러 낸다.

- CORRECTIONS: 주최 측 공지에서 확인한 대회만 (원문 값, 바른 값)으로 적는다.
  원문 값이 그대로일 때만 바꾼다. 원문이 달라지면 바꾸지 않고 로그로 알린다.
- 그 밖에 앞뒤가 맞지 않는 접수 기간은 짐작으로 고치지 않는다. 로그에 남기고
  registration_period를 뺀다(원문에 접수 기간이 없는 대회와 같은 모양).
"""

import re
from datetime import date

CORRECTIONS = {
    # 2027 아산희망나눔 마라톤 — 참가비안내 "접수 기간"
    "42020": {
        "source": "https://asanhope2027.imweb.me/#race/fee",
        "registration_period": ("2026년12월4일~2026년3월20일", "2026년12월4일~2027년3월20일"),
    },
    # 2027 금산 인삼 웰빙 마라톤대회 — 주최 측 대회 목록의 접수 남은 날짜와 대회 정보의 registDeadline
    "41949": {
        "source": "https://user-api.mara1080.com/api/v1/public/event/6397382b-be8d-4aee-b724-68f9fad03f29",
        "registration_period": ("2026년10월29일~2027년12월31일", "2026년10월29일~2027년1월31일"),
    },
    # 2027 무주 반딧불 하프 마라톤 — 위와 같음
    "41959": {
        "source": "https://user-api.mara1080.com/api/v1/public/event/6b68a627-24cf-4844-ac1d-9358b2a54227",
        "registration_period": ("2026년11월4일~2027년2월31일", "2026년11월4일~2027년1월31일"),
    },
    # 제3회 영광광풍마라톤 — 위와 같음
    "41875": {
        "source": "https://user-api.mara1080.com/api/v1/public/event/92394e8e-a27c-4c3a-b286-7233340a9e7a",
        "registration_period": ("2026년9월17일~2027년2월30일", "2026년9월17일~2027년2월28일"),
    },
    # 제39회 지리산 — 대회 일정의 "접수기간"(시작일도 원문과 다르다)
    "41964": {
        "source": "http://www.koreatrail.net/home/main.php",
        "registration_period": ("2026년11월8일~2027년4월31일", "2026년5월25일~2027년4월30일"),
    },
    # 2027 머니투데이방송 삼일절 마라톤 — 공지 "12/8(화) 1차 신청접수 마감". 1월 중순 뒤 2차 접수가 열릴 수 있다
    "41901": {
        "source": "https://mara1080.com/event/83acaaf1-1e30-411a-ac71-5e909ba1f7d9/notices/notice/8b339945-685b-4620-bae9-4af7906616e4",
        "registration_period": ("2026년10월6일~2027년3월1일", "2026년10월6일~2026년12월8일"),
    },
    # 2027 평창 대관령 알몸마라톤 — 공지 "최종마감일은 2027.01.11(월)"
    "41985": {
        "source": "https://mara1080.com/event/d243ad5f-f193-4e72-9c7e-c46969437cf8/notices/notice/b510d565-7a0c-46d1-b7e2-6839d3e0d5ac",
        "registration_period": ("2026년11월19일~2027년1월31일", "2026년11월19일~2027년1월11일"),
    },
    # 2027 전마협 새해맞이 무료초청10k 런 — 대회 정보의 registDeadline
    "42067": {
        "source": "https://user-api.mara1080.com/api/v1/public/event/a78b48b3-2703-4fda-bdc7-5598f5154fc5",
        "registration_period": ("2026년12월23일~2027년1월10일", "2026년12월23일~2027년1월7일"),
    },
    # 2027 전마협 청주 무심천 노을 마라톤 — 위와 같음
    "41988": {
        "source": "https://user-api.mara1080.com/api/v1/public/event/b8949d3b-ed3e-4cc5-86d1-49f7e1b02546",
        "registration_period": ("2026년11월20일~2027년2월20일", "2026년11월20일~2027년1월31일"),
    },
    # 제28회 이천 도자기 마라톤 — 위와 같음
    "41986": {
        "source": "https://user-api.mara1080.com/api/v1/public/event/2b3a03c4-4fc6-4d34-8a33-2449fafcaa23",
        "registration_period": ("2026년11월23일~2027년3월14일", "2026년11월23일~2027년2월28일"),
    },
    # 2027 무안 해안 노을길 걷기 및 마라톤 — 위와 같음
    "42050": {
        "source": "https://user-api.mara1080.com/api/v1/public/event/8f263431-f721-425d-b16a-e20727c3e11e",
        "registration_period": ("2026년12월16일~2027년3월31일", "2026년12월16일~2027년3월1일"),
    },
    # 제15회 산불예방 남산 우정마라톤 — 대회 일정의 "접수기간"
    "42002": {
        "source": "http://www.koreatrail.net/home/main.php",
        "registration_period": ("2026년11월29일~2027년2월14일", "2026년3월22일~2027년3월10일"),
    },
    # 제6회 산악울트라 — 위와 같음
    "41930": {
        "source": "http://www.koreatrail.net/home/main.php",
        "registration_period": ("2026년10월15일~2027년3월31일", "2026년3월17일~2027년2월28일"),
    },
    # 3·1절 108주년 기념 마라톤 — 국립인천대학교 송도캠퍼스
    "42066": {
        "source": "https://31day.co.kr/info/rally",
        "region": ("경기", "인천"),
    },
    # 2027 무의도구석구석 국제트레일런 — 대회일 2027.05.09(일), 인천 중구 무의도. 원문은 2026년 목록에 있다
    "42063": {
        "source": "https://cafe.naver.com/matrailrun",
        "year": ("2026", "2027"),
        "day_of_week": ("토", "일"),
        "region": ("경기", "인천"),
    },
}

_PERIOD = re.compile(
    r"(\d{4})년(\d{1,2})월(\d{1,2})일\s*~\s*(\d{4})년(\d{1,2})월(\d{1,2})일"
)


def warn(message):
    # "::warning::"은 GitHub Actions 실행 화면 위쪽에 따로 모아 보여 준다
    print(f"::warning::{message}")


def misfiled_ids(listed_year, target_years):
    """listed_year 목록에 잘못 실렸지만 실제로는 수집 대상 연도인 대회 번호."""
    return {
        event_id
        for event_id, fix in CORRECTIONS.items()
        if "year" in fix and fix["year"][0] == listed_year and fix["year"][1] in target_years
    }


def misfiled_years(target_years):
    """수집 대상 연도는 아니지만 잘못 실린 대회를 찾으러 더 읽을 연도."""
    years = {fix["year"][0] for fix in CORRECTIONS.values() if "year" in fix}
    return sorted(y for y in years - set(target_years) if misfiled_ids(y, target_years))


def period_problem(event):
    """접수 기간의 문제를 글로 돌려준다. 문제가 없거나 접수 기간이 없으면 None."""
    match = _PERIOD.search(event.get("registration_period") or "")
    if not match:
        return None
    numbers = [int(n) for n in match.groups()]
    try:
        start, end = date(*numbers[:3]), date(*numbers[3:])
    except ValueError:
        return "없는 날짜"
    if end < start:
        return "마감이 접수 시작보다 빠름"
    try:
        race = date(int(event["year"]), event["month"], event["day"])
    except (TypeError, ValueError):
        return None
    if start > race:
        return "접수 시작이 대회 날보다 늦음"
    if end > race:
        return "마감이 대회 날보다 늦음"
    return None


def apply_corrections(events):
    """events를 제자리에서 고친다."""
    for event in events:
        label = f"{event.get('event_id')} {event.get('event_name')}"
        fix = CORRECTIONS.get(event.get("event_id"), {})
        for field, pair in fix.items():
            if field == "source" or event.get(field) is None:
                continue
            wrong, right = pair
            if event[field] == wrong:
                event[field] = right
                print(f"바로잡음: {label} {field} {wrong} → {right}")
            elif event[field] != right:
                warn(f"원문이 바뀌어 바로잡지 않음, 다시 확인 필요: {label} {field} {event[field]} ({fix['source']})")

        problem = period_problem(event)
        if problem:
            period = event.pop("registration_period")
            warn(
                f"접수 기간을 뺌({problem}): {label} "
                f"대회일 {event['year']}-{event['month']}-{event['day']}, 접수 {period}, {event.get('homepage', '')}"
            )
