import os, time, asyncio
from typing import Any, Dict, List, Optional
import aiohttp

AMADEUS_BASE = "https://api.amadeus.com" if os.getenv("AMADEUS_ENV","test") == "prod" else "https://test.api.amadeus.com"
CLIENT_ID = os.getenv("AMADEUS_API_KEY")
CLIENT_SECRET = os.getenv("AMADEUS_API_SECRET")
DEFAULT_CURRENCY = os.getenv("DEFAULT_CURRENCY", "KRW")

# 일본 주요 도시(멀티공항 코드 포함)
JP_CITY_CODES = ["TYO","OSA","SPK","NGO","FUK","OKA"]

_TOKEN: Dict[str, Any] = {"access_token": None, "expires_at": 0}

class AmadeusError(Exception):
    pass

async def _get_token(session: aiohttp.ClientSession) -> str:
    global _TOKEN
    if _TOKEN["access_token"] and time.time() < _TOKEN["expires_at"] - 60:
        return _TOKEN["access_token"]
    if not CLIENT_ID or not CLIENT_SECRET:
        raise AmadeusError("Missing AMADEUS_API_KEY / AMADEUS_API_SECRET")
    data = {
        "grant_type": "client_credentials",
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
    }
    async with session.post(f"{AMADEUS_BASE}/v1/security/oauth2/token",
                            data=data,
                            headers={"Content-Type":"application/x-www-form-urlencoded"}) as r:
        j = await r.json()
        if r.status != 200:
            raise AmadeusError(f"OAuth failed ({r.status}): {j}")
        _TOKEN["access_token"] = j["access_token"]
        _TOKEN["expires_at"] = time.time() + int(j.get("expires_in", 1800))
        return _TOKEN["access_token"]

def _hhmm(dt_iso: Optional[str]) -> Optional[str]:
    return dt_iso.split("T")[1][:5] if dt_iso else None

def _within(hhmm: Optional[str], after: Optional[str], before: Optional[str]) -> bool:
    if not hhmm or (not after and not before):
        return True
    return (after <= hhmm if after else True) and (hhmm <= before if before else True)

async def _search_one_roundtrip(session: aiohttp.ClientSession, token: str, *,
                                origin: str, dest: str, date: str,
                                adults: int, currency: str, max_offers: int) -> List[Dict[str, Any]]:
    body = {
        "currencyCode": currency,
        "originDestinations": [
            {"id":"1","originLocationCode": origin,"destinationLocationCode": dest,
             "departureDateTimeRange": {"date": date}},
            {"id":"2","originLocationCode": dest,"destinationLocationCode": origin,
             "departureDateTimeRange": {"date": date}},
        ],
        "travelers": [{"id":str(i+1),"travelerType":"ADULT"} for i in range(adults)],
        "sources": ["GDS"],
        "searchCriteria": {"maxFlightOffers": max_offers},
    }
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    async with session.post(f"{AMADEUS_BASE}/v2/shopping/flight-offers", json=body, headers=headers) as r:
        j = await r.json()
        if r.status >= 400:
            raise AmadeusError(f"Search error {r.status}: {j}")
    results = []
    for fo in j.get("data", []):
        itins = fo.get("itineraries", [])
        if len(itins) < 2:
            continue
        out_segs = itins[0]["segments"]
        ret_segs = itins[1]["segments"]
        out_dep = out_segs[0]["departure"]["at"]
        ret_dep = ret_segs[0]["departure"]["at"]
        results.append({
            "provider": "amadeus",
            "date": date,
            "dest": dest,
            "price": float(fo["price"]["grandTotal"]),
            "currency": fo["price"]["currency"],
            "out": {
                "from": out_segs[0]["departure"]["iataCode"],
                "to": out_segs[-1]["arrival"]["iataCode"],
                "depart_at": out_dep,
                "arrive_at": itins[0]["segments"][-1]["arrival"]["at"],
                "stops": len(out_segs) - 1,
            },
            "back": {
                "from": ret_segs[0]["departure"]["iataCode"],
                "to": ret_segs[-1]["arrival"]["iataCode"],
                "depart_at": ret_dep,
                "arrive_at": itins[1]["segments"][-1]["arrival"]["at"],
                "stops": len(ret_segs) - 1,
            },
            # 예약 편의 링크(딥링크 아님)
            "book_url": f"https://www.google.com/travel/flights?hl=ko#flt={origin}.{dest}.{date}*{dest}.{origin}.{date}",
        })
    return results

async def search_daytrip_single_date(*, origin: str, date: str, adults: int = 1,
    depart_after: Optional[str] = None, depart_before: Optional[str] = None,
    return_after: Optional[str] = None, return_before: Optional[str] = None,
    currency: Optional[str] = None, jp_codes: Optional[List[str]] = None,
    per_city_max: int = 12, limit: int = 5) -> List[Dict[str, Any]]:
    currency = currency or DEFAULT_CURRENCY
    jp_list = jp_codes or JP_CITY_CODES
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=35)) as session:
        token = await _get_token(session)
        tasks = [
            _search_one_roundtrip(session, token, origin=origin, dest=dest, date=date,
                                   adults=adults, currency=currency, max_offers=per_city_max)
            for dest in jp_list
        ]
        groups = await asyncio.gather(*tasks, return_exceptions=True)
    offers: List[Dict[str, Any]] = []
    for g in groups:
        if isinstance(g, Exception):
            continue
        offers.extend(g)
    # 시간대 필터
    filtered = []
    for o in offers:
        out_ok = _within(_hhmm(o["out"]["depart_at"]), depart_after, depart_before)
        ret_ok = _within(_hhmm(o["back"]["depart_at"]), return_after, return_before)
        if out_ok and ret_ok:
            filtered.append(o)
    filtered.sort(key=lambda x: x["price"])  # 최저가 우선
    return filtered[:limit]

async def search_daytrip_multiple_dates(*, origin: str, dates: List[str], adults: int = 1,
    depart_after: Optional[str] = None, depart_before: Optional[str] = None,
    return_after: Optional[str] = None, return_before: Optional[str] = None,
    currency: Optional[str] = None, jp_codes: Optional[List[str]] = None,
    per_city_max: int = 10, concurrency: int = 5, limit: int = 5) -> List[Dict[str, Any]]:
    currency = currency or DEFAULT_CURRENCY
    jp_list = jp_codes or JP_CITY_CODES
    sem = asyncio.Semaphore(concurrency)
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=40)) as session:
        token = await _get_token(session)
        async def one(dest: str, dt: str):
            async with sem:
                return await _search_one_roundtrip(session, token, origin=origin, dest=dest, date=dt,
                                                   adults=adults, currency=currency, max_offers=per_city_max)
        tasks = [one(dest, dt) for dest in jp_list for dt in dates]
        groups = await asyncio.gather(*tasks, return_exceptions=True)
    offers: List[Dict[str, Any]] = []
    for g in groups:
        if isinstance(g, Exception):
            continue
        offers.extend(g)
    filtered = []
    for o in offers:
        out_ok = _within(_hhmm(o["out"]["depart_at"]), depart_after, depart_before)
        ret_ok = _within(_hhmm(o["back"]["depart_at"]), return_after, return_before)
        if out_ok and ret_ok:
            filtered.append(o)
    filtered.sort(key=lambda x: x["price"])  # 월 전체에서 최저가 상위 5
    return filtered[:limit]