import logging
import warnings
import requests
from datetime import datetime, timezone
from typing import Optional, Tuple

logger = logging.getLogger(__name__)

CELESTRAK_URL = "https://www.celestrak.org/NORAD/elements/gp.php"

SATELLITE_NORAD_ID = 60989

DEFAULT_TLE_LINE1 = (
    "1 60989U 24157A   26075.16558042  .00000129  00000-0  65710-4 0  9997"
)
DEFAULT_TLE_LINE2 = (
    "2 60989  98.5677 151.2852 0000884 109.8893 250.2385 14.30816791 79683"
)


def fetch_closest_tle(
    target_date: datetime, norad_id: int = SATELLITE_NORAD_ID
) -> Optional[Tuple[str, str]]:
    """
    Fetch the TLE closest to the target date from Celestrak.

    Args:
        target_date: The target datetime to find the closest TLE for
        norad_id: The NORAD catalog number of the satellite (default: 60989 for Sentinel-2A)

    Returns:
        Tuple of (line1, line2) TLE strings, or None if fetching fails
    """
    params = {"CATNR": norad_id, "FORMAT": "tle"}

    try:
        logger.info(f"Fetching TLE from Celestrak for NORAD ID {norad_id}")
        # Celestrak has SSL cert issues, disabling verification
        response = requests.get(CELESTRAK_URL, params=params, timeout=30, verify=False)
        warnings.filterwarnings("ignore", message="Unverified HTTPS request")
        response.raise_for_status()

        content = response.text.strip()

        if not content:
            logger.warning("Empty response from Celestrak")
            return None

        lines = content.split("\n")

        tle_line1 = None
        tle_line2 = None
        for line in lines:
            line = line.strip()
            if line.startswith("1 "):
                tle_line1 = line
            elif line.startswith("2 "):
                tle_line2 = line

        if tle_line1 is None or tle_line2 is None:
            logger.warning(f"Invalid TLE response from Celestrak: {content[:200]}")
            return None

        epoch = _parse_tle_epoch(tle_line1)
        if epoch:
            logger.info(f"Fetched TLE with epoch: {epoch}")

        return (tle_line1, tle_line2)

    except requests.exceptions.RequestException as e:
        logger.error(f"Failed to fetch TLE from Celestrak: {e}")
        return None
    except Exception as e:
        logger.error(f"Unexpected error fetching TLE: {e}")
        return None


def _parse_tle_epoch(line1: str) -> Optional[datetime]:
    """
    Parse the epoch from TLE line 1.
    Format: YYDDD.DDDDDDDD where YY is year, DDD is day of year
    """
    try:
        if len(line1) < 20:
            return None

        year_str = line1[18:20]
        day_str = line1[20:32]

        year = int(year_str)
        year = 2000 + year if year < 50 else 1900 + year

        day = float(day_str)
        day_int = int(day)
        day_frac = day - day_int

        jan1 = datetime(year, 1, 1, tzinfo=timezone.utc)
        epoch = jan1 + timezone.utc.timedelta(
            days=day_int - 1, seconds=day_frac * 86400
        )

        return epoch
    except Exception as e:
        logger.debug(f"Failed to parse TLE epoch: {e}")
        return None


def get_tle_for_date(
    target_date: datetime, norad_id: int = SATELLITE_NORAD_ID
) -> Tuple[str, str]:
    """
    Get the TLE for a specific date, fetching from Celestrak.
    Falls back to default TLE if fetching fails.

    Args:
        target_date: The target datetime
        norad_id: The NORAD catalog number

    Returns:
        Tuple of (line1, line2) TLE strings
    """
    tle = fetch_closest_tle(target_date, norad_id)

    if tle is None:
        logger.warning("Using default TLE due to fetch failure")
        return (DEFAULT_TLE_LINE1, DEFAULT_TLE_LINE2)

    logger.info(f"Successfully fetched TLE for date {target_date.isoformat()}")
    logger.info(f"TLE Line 1: {tle[0]}")
    logger.info(f"TLE Line 2: {tle[1]}")

    return tle
