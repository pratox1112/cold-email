"""Gmail API service with OAuth. First run opens a browser to log in; the token is saved
outside the repo in %USERPROFILE%\\.cold-email\\token.json.

No send scope: Python only creates drafts, edits labels and reads. Sending happens in Apps Script.
"""
import sys

from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from common import CREDENTIALS_FILE, SECRETS_DIR, TOKEN_FILE

SCOPES = [
    "https://www.googleapis.com/auth/gmail.compose",  # create drafts
    "https://www.googleapis.com/auth/gmail.modify",   # labels, read threads for replies
]


def _login() -> Credentials:
    if not CREDENTIALS_FILE.exists():
        sys.exit(
            f"Missing {CREDENTIALS_FILE}.\n"
            "Download your OAuth client (Desktop app) JSON from Google Cloud Console and save it there.\n"
            "See docs/gmail-setup.md."
        )
    """Browser login with a small multi-threaded local server.

    The library's built-in run_local_server handles one connection at a time, and Chrome/Edge
    often open an idle speculative connection first, which leaves it hanging forever.
    """
    import threading
    import webbrowser
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from urllib.parse import parse_qs, urlparse

    port = 8765
    flow = InstalledAppFlow.from_client_secrets_file(
        str(CREDENTIALS_FILE), SCOPES, redirect_uri=f"http://127.0.0.1:{port}/"
    )
    auth_url, _ = flow.authorization_url(prompt="consent", access_type="offline")
    result: dict = {}
    done = threading.Event()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            q = parse_qs(urlparse(self.path).query)
            if "code" in q or "error" in q:
                result.update({k: v[0] for k, v in q.items()})
                msg = ("Login complete. You can close this tab and go back to the terminal."
                       if "code" in q else f"Login failed: {q['error'][0]}. Go back to the terminal.")
                done.set()
            else:
                msg = "Waiting for Google sign-in..."
            body = msg.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):  # keep the terminal quiet
            pass

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(
        "\nOpening Google sign-in in your browser. Leave this terminal running until the tab\n"
        "says 'Login complete'. If no tab opens, paste this URL into your browser:\n\n"
        f"{auth_url}\n",
        file=sys.stderr,
    )
    webbrowser.open(auth_url)
    try:
        if not done.wait(timeout=600):
            sys.exit("Timed out after 10 minutes waiting for the browser login. Run the command again.")
    finally:
        server.shutdown()
        server.server_close()
    if "error" in result:
        sys.exit(f"Google sign-in failed: {result['error']}")
    flow.fetch_token(code=result["code"])
    return flow.credentials


def get_service():
    SECRETS_DIR.mkdir(parents=True, exist_ok=True)
    creds = None
    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except RefreshError:
                # Testing-mode tokens expire after 7 days: log in again.
                print("Gmail token expired, opening browser to log in again...", file=sys.stderr)
                creds = _login()
        else:
            creds = _login()
        TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


def get_or_create_label(svc, name: str) -> str:
    labels = svc.users().labels().list(userId="me").execute().get("labels", [])
    for lab in labels:
        if lab["name"] == name:
            return lab["id"]
    created = (
        svc.users()
        .labels()
        .create(
            userId="me",
            body={"name": name, "labelListVisibility": "labelShow", "messageListVisibility": "show"},
        )
        .execute()
    )
    return created["id"]


def label_draft(svc, draft: dict, add: list[str] = (), remove: list[str] = ()) -> None:
    """Apply labels to a draft's thread (Apps Script reads thread labels)."""
    body = {"addLabelIds": list(add), "removeLabelIds": list(remove)}
    svc.users().threads().modify(userId="me", id=draft["message"]["threadId"], body=body).execute()
