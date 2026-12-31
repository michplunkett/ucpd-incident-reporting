import os

# Application Constants

# Date/Time Constants
CSV_DATE_TIME_FORMAT = "%Y-%m-%d %H:%M:%S%:z"
TABLE_DATE_TIME_FORMAT = "%Y/%m/%d %H:%M"
TIMEZONE_CHICAGO = "America/Chicago"
UCPD_DATE_FORMAT = "%m/%d/%y %I:%M %p"
UCPD_MDY_DATE_FORMAT = "%m/%d/%Y"
UCPD_MDY_KEY_DATE_FORMAT = "%Y-%m-%d"
UTC_DATE_TIME_FORMAT = "%Y-%m-%dT%H:%M:%S%z"

# Environment Constants
ENV_GCP_CREDENTIALS = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "")
ENV_GCP_DEPLOY = os.getenv("GCP_DEPLOY", "").strip().lower() in {
    "1",
    "true",
    "yes",
}
# The "yourcode" in yourcode.goatcounter.com. Visits are only counted when set.
ENV_GOATCOUNTER_CODE = os.getenv("GOATCOUNTER_CODE", "").strip()

# File Constants
FILE_TYPE_JSON = "json"

# Incident Constants
KEY_ID = "ucpd_id"
KEY_REPORTED = "reported"
KEY_REPORTED_DATE = "reported_date"
KEY_SEASON = "season"
KEY_TYPE = "incident"
KEY_TYPES = "types"
KEY_VALIDATED_ADDRESS = "validated_address"
KEY_VALIDATED_LOCATION = "validated_location"

# Type Constants
TYPE_INFORMATION = "Information"

# Season Constants
ALL_SEASONS = "all"
# The season menu's values and labels, in the order they are listed.
SEASON_OPTIONS = {
    ALL_SEASONS: "All Seasons",
    **{s.lower(): s for s in ("Spring", "Summer", "Fall", "Winter")},
}
