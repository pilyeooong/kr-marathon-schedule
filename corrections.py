"""원문(roadrun.co.kr)에 잘못 적힌 값을 바로잡고, 이상한 접수 기간을 걸러 낸다.

- CORRECTIONS: 주최 측 공지에서 확인한 대회만 (원문 값, 바른 값)으로 적는다.
  바른 값이 None이면 그 값을 뺀다. 원문 값이 그대로일 때만 바꾼다. 원문이 달라지면 바꾸지 않고 로그로 알린다.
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
    # 제21회 창녕부곡온천마라톤 — 공지 "전 종목 선착순 접수 마감 안내"(2026-12-07). 추가 신청은 받지 않는다
    "41990": {
        "source": "https://cngmarathon.co.kr/bbs/board.php?bo_table=notice&wr_id=79",
        "registration_period": ("2026년12월7일~2027년1월8일", "2026년12월7일~2026년12월7일"),
    },
    # 제34회 315마라톤 — 선착순 모집이 끝났지만 끝난 날이 공지에 없어 접수 기간을 뺀다. 추가 모집을 할 수 있다
    "41974": {
        "source": "https://www.masanmarathon.or.kr/marathon34/application_info.php",
        "registration_period": ("2026년12월21일~2027년2월28일", None),
    },
    # 2027 인천k-마라톤 — 공지 "추가접수 안내"(2026-11-13). 11월 14일부터 선착순으로 받고 있고 끝나는 날이 공지에 없다
    "41970": {
        "source": "https://k-player.or.kr/incheon2027/community/notice/eac43217-3e77-4224-9027-5ad83db5fdf1",
        "registration_period": ("2026년12월3일~2026년12월30일", None),
    },
    # 2027 제11회 포항철강마라톤 — 첫 화면의 "신청기간 추후 안내 예정". 공지가 나오면 고친다
    "41995": {
        "source": "http://phsteelrun.com/home/main.ubs",
        "registration_period": ("2027년1월4일~2027년1월31일", None),
    },
    # 2027 통일기원포항마라톤 — 대회요강의 접수 시작과 종료. 2차 신청은 2027년 1월 4일 10시부터
    "41971": {
        "source": "https://www.phrun.co.kr/page/guide",
        "registration_period": ("2026년12월17일~2027년1월31일", "2026년12월17일~2027년2월28일"),
    },
    # 2027 부안해변마라톤 — 대회 개요의 "접수기간"
    "42053": {
        "source": "http://buan.myrunup.kr/home/main.ubs",
        "registration_period": ("2026년12월30일~2027년1월31일", "2026년12월30일~2027년2월28일"),
    },
    # 대전 디트레일레이스 스프링 인 대덕 — 대회 공지의 "접수 기간"
    "42069": {
        "source": "https://dtrail.co.kr/",
        "registration_period": ("2027년1월1일~2027년3월31일", "2027년1월1일~2027년4월10일"),
    },
    # 제4회 마스터즈 하프 마라톤 — 대회 안내의 "접수마감"
    "42011": {
        "source": "http://mastershalf.kr/info/",
        "registration_period": ("2026년12월1일~2027년5월23일", "2026년12월1일~2027년5월16일"),
    },
    # 부산 회동호트레일 — 대회요강의 "신청기간"
    "41787": {
        "source": "http://www.mtrailrun.kr/run/1000.asp?T=3&wgu=1&wma=340",
        "registration_period": ("2026년12월17일~2027년2월28일", "2026년12월17일~2027년2월27일"),
    },
    # 서울 관악산트레일 — 대회요강의 "신청기간"
    "41642": {
        "source": "http://www.mtrailrun.kr/run/1000.asp?T=3&wgu=1&wma=341",
        "registration_period": ("2026년12월6일~2027년1월16일", "2026년12월6일~2027년3월6일"),
    },
    # 서대문독립민주마라톤 — 대회 안내의 "접수 기간"
    "42051": {
        "source": "https://sdmrun.com/about",
        "registration_period": ("2026년12월17일~2027년1월28일", "2026년12월14일~2027년1월28일"),
    },
    # 제2회 입춘대길 춘천소양강마라톤 — 대회요강의 "접수기간"
    "42014": {
        "source": "https://ccpmarathon.kr/spring/info.html",
        "registration_period": ("2026년12월3일~2027년2월12일", "2026년12월2일~2027년2월12일"),
    },
    # 제11회 산불조심한국 서울마라톤 — 대회요강의 "접수기간"
    "41963": {
        "source": "https://www.nobulrun.com/?link=document&doc=20261015221303&asno=20261015221303_9356&csno=BQ1899&pcmb=pc",
        "registration_period": ("2026년11월8일~2027년1월31일", "2026년11월10일~2027년1월31일"),
    },
    # 2027 부산다대포마라톤 — 첫 화면 알림창 "12월 31일(목) 추가접수 모집마감"
    "41981": {
        "source": "https://dadaeporun.kr/main.php",
        "registration_period": ("2026년11월17일~2026년12월20일", "2026년11월17일~2026년12월31일"),
        # 공지 "출발 시간 변경 안내": https://dadaeporun.kr/bbs/board.php?bo_table=id_noticeNew2027&wr_id=15
        "start_time": ("08:00", "07:30"),
    },
    # 제23회 밀양아리랑마라톤 — 참가신청 안내의 "접수기간"
    "41900": {
        "source": "http://www.miryangmarathon.com/join/info.php",
        "registration_period": ("2026년11월2일~2026년12월10일", "2026년11월2일~2026년12월18일"),
    },
    # 제26회 합천벚꽃마라톤 — 공지 "전종목 선착순 접수 마감 안내"(2026-12-02)
    "41980": {
        "source": "https://hcmrt.or.kr/bbs/board.php?bo_table=notice&wr_id=77",
        "registration_period": ("2026년12월1일~2026년12월31일", "2026년12월1일~2026년12월2일"),
    },
    # 2027 네버스탑 1500K 돌파 팀 마라톤 — 대회 안내 "모집은 12월 30일에 모두 마감"
    "42027": {
        "source": "https://comport.kr/sub/NEVERSTOP/about.html",
        "registration_period": ("2026년12월8일~2026년12월31일", "2026년12월8일~2026년12월30일"),
    },
    # 2027 전마협 청주 무심천 투데이 마라톤 — 필독 공지 "12/30(수) 1차 신청접수 마감"
    "41878": {
        "source": "https://mara1080.com/event/b1aef378-cf4a-43b9-b2fd-a2d1ae33bc15/notices/notice/db235f97-be75-4b71-8aa3-2a78fb852ed6",
        "registration_period": ("2026년9월17일~2026년12월31일", "2026년9월17일~2026년12월30일"),
    },
    # 2027 성남 런 페스티벌 — 공지 "참가 접수 및 결제 금지 안내": 개최일 미정, 1월 중 접수를 열 예정
    "42058": {
        "source": "https://snrun.co.kr/notice/?bmode=view&idx=177319655&t=board",
        "registration_period": ("2027년1월20일~2027년2월22일", None),
    },
    # 국립창원대&MBC경남 제3회 벚꽃마라톤 — 대회요강의 접수기간 "2027년 1월중"(첫 화면은 "공개 예정")
    "42062": {
        "source": "https://run.cwnu.ac.kr/site/cwnurun",
        "registration_period": ("2027년1월25일~2027년2월25일", None),
    },
    # 희망드림 제24회 새벽강변 국제마라톤 — 첫 화면 "출발: 오전 7시 30분"
    "41968": {
        "source": "https://amarunsb.com/main",
        "start_time": ("08:00", "07:30"),
    },
    # 2027 경기수원국제하프마라톤 — 대회 개요 "07:30 출발 (06:30 집결)"
    "41983": {
        "source": "https://ggimarathon.com/ggimarathon/",
        "start_time": ("7", "07:30"),
    },
    # 2027 동계훈련마라톤대회 — 대회요강 "오전 9시 30분 출발"
    "41987": {
        "source": "https://kihogprun.co.kr/info/rally",
        "start_time": ("9", "09:30"),
    },
    # 제23회 영덕해변전국마라톤 — 대회요강의 행사시간 "08:30 하프출발"
    "42024": {
        "source": "http://www.runmp.kr/s1p1",
        "start_time": ("008", "08:30"),
    },
    # 2027 서울마라톤 — 접수 일정 안내의 "본 접수"(풀코스 6월 1~2일, 10km 6월 3일)
    "41626": {
        "source": "https://seoul-marathon.com/90",
        "registration_period": ("2026년6월8일~2026년6월18일", "2026년6월1일~2026년6월3일"),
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
                if right is None:
                    del event[field]
                else:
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
