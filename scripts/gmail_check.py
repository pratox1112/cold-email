"""Phase 0 exit check: prints the Gmail address and the number of drafts."""
from common import load_config, print_json
from gmail_auth import get_service

svc = get_service()
profile = svc.users().getProfile(userId="me").execute()
drafts = svc.users().drafts().list(userId="me", maxResults=500).execute().get("drafts", [])
cfg = load_config()
print_json(
    {
        "gmail": profile["emailAddress"],
        "matches_config": profile["emailAddress"].lower() == cfg.get("gmail", "").lower(),
        "draft_count": len(drafts),
    }
)
