import re
from dataclasses import dataclass
from typing import List, Optional, Sequence

from bmsTypes import CinemaPageApiResponse


@dataclass
class ShowtimeMatch:
    date: str
    movie: str
    format: str
    showtime: str
    price: str
    avail_status: str

    def to_dict(self) -> dict:
        return {
            "date": self.date,
            "movie": self.movie,
            "format": self.format,
            "showtime": self.showtime,
            "price": self.price,
            "avail_status": self.avail_status,
        }


# BookMyShow spells the same screen type differently from cinema to cinema,
# e.g. "MS-Infinity Vsn 3d" and "MS - Inf Vsn 4DX 3D" for Infinity Vision.
_FORMAT_ALIASES = [
    (re.compile(r"^MS (?=INF)"), ""),
    (re.compile(r"\bINF(?:INITY)? (?:VSN|VISION)\b"), "INFINITY VISION"),
]


def normalize_format(label: Optional[str]) -> str:
    """Canonical, case-insensitive form of a screen-type label."""
    text = re.sub(r"[^0-9A-Z]+", " ", (label or "").upper()).strip()
    for pattern, replacement in _FORMAT_ALIASES:
        text = pattern.sub(replacement, text)
    return text


def _price_range(show) -> str:
    low = (show.MinPrice or "").strip()
    high = (show.MaxPrice or "").strip()
    if not low and not high:
        return ""
    if not high or low == high:
        return f"₹{low}"
    return f"₹{low}–₹{high}"


def find_matches(
    response: Optional[CinemaPageApiResponse],
    movie_title: str,
    formats: Optional[Sequence[str]],
    date_code: str,
) -> List[ShowtimeMatch]:
    """Return every showtime whose movie title contains ``movie_title``.

    ``formats`` empty/None means "any format". A match requires at least one
    listed showtime, which is what "tickets are available" actually means.

    When the requested date has no shows yet, BookMyShow does not return an
    empty response: it silently falls back to the nearest date that does have
    shows. Only showtimes actually dated ``date_code`` count, otherwise a show
    on today's date would be reported as available on every future date.
    """
    if response is None or not response.ShowDetails:
        return []

    needle = (movie_title or "").strip().lower()
    if not needle:
        return []

    wanted = {normalize_format(f) for f in (formats or []) if f and f.strip()}
    date_code = (date_code or "").strip()

    matches: List[ShowtimeMatch] = []
    for detail in response.ShowDetails:
        if (detail.Date or "").strip() != date_code:
            continue
        for event in detail.Event or []:
            if needle not in (event.EventTitle or "").lower():
                continue
            for child in event.ChildEvents or []:
                dimension = (child.EventDimension or "").strip()
                if wanted and normalize_format(dimension) not in wanted:
                    continue
                for show in child.ShowTimes or []:
                    show_date = (show.ShowDateCode or "").strip()
                    if show_date and show_date != date_code:
                        continue
                    matches.append(
                        ShowtimeMatch(
                            date=date_code,
                            movie=event.EventTitle,
                            format=dimension,
                            showtime=(show.ShowTime or "").strip(),
                            price=_price_range(show),
                            avail_status=(show.AvailStatus or "").strip(),
                        )
                    )
    return matches
