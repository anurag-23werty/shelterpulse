import os

def env(name, default=None):
    return os.environ.get(name, default)

TABLES = {
    "shelters": env("SHELTERS_TABLE", "Shelters"),
    "snapshots": env("SNAPSHOTS_TABLE", "Snapshots"),
    "weather": env("WEATHER_TABLE", "Weather"),
    "reports": env("REPORTS_TABLE", "Reports"),
    "teams": env("TEAMS_TABLE", "Teams"),
    "assignments": env("ASSIGNMENTS_TABLE", "Assignments"),
    "audit": env("AUDIT_TABLE", "AuditLog"),
}
RAW_BUCKET = env("RAW_BUCKET", "shelterpulse-raw")
DUSIB_REPORT_URL = env("DUSIB_REPORT_URL", "https://www.delhishelterboard.in/occupancy-report/")
DUSIB_DETAIL_URL = "https://www.delhishelterboard.in/occupancy-report/ns-detail.php?nsid={nsid}"
USER_AGENT = env("USER_AGENT", "ShelterPulse-hackathon/0.1 (WeMakeDevs x AWS Winter Hacks)")
USE_SAGEMAKER = env("USE_SAGEMAKER", "false").lower() == "true"
SAGEMAKER_ENDPOINT = env("SAGEMAKER_ENDPOINT", "")
OPENSEARCH_ENDPOINT = env("OPENSEARCH_ENDPOINT", "")
LOCALSTACK = env("LOCALSTACK_HOSTNAME") is not None or env("AWS_ENDPOINT_URL") is not None
