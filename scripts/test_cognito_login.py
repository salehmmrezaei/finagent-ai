
import base64
import hashlib
import secrets
import time
import webbrowser
from uuid import uuid4
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlencode, urlparse

import httpx

from finagent.core.config import get_settings


def main():
    settings = get_settings()

    domain = settings.cognito_domain.rstrip("/")

    if not domain.startswith("https://"):
        domain = f"https://{domain}"

    redirect_uri = "http://localhost:3000/callback"

    # Generate PKCE verifier and challenge.
    code_verifier = secrets.token_urlsafe(64)

    code_challenge = base64.urlsafe_b64encode(
        hashlib.sha256(code_verifier.encode()).digest()
    ).decode().rstrip("=")

    # Protect against OAuth request forgery.
    state = secrets.token_urlsafe(32)

    callback_result = {}

    class CallbackHandler(BaseHTTPRequestHandler):

        def log_message(self, format, *args):
            # Avoid logging authorization codes.
            pass

        def do_GET(self):
            parsed = urlparse(self.path)

            if parsed.path != "/callback":
                self.send_error(404)
                return

            params = parse_qs(parsed.query)

            if params.get("state", [None])[0] != state:
                self.send_error(400, "Invalid OAuth state")
                return

            code = params.get("code", [None])[0]

            if not code:
                callback_result["error"] = True
                self.send_error(400, "Authentication failed")
                return

            callback_result["code"] = code

            self.send_response(200)
            self.send_header(
                "Content-Type", "text/plain; charset=utf-8"
            )
            self.send_header("Cache-Control", "no-store")
            self.end_headers()

            self.wfile.write(
                b"Login completed. You can close this tab."
            )

    # Construct the Cognito authorization URL.
    authorize_url = (
        f"{domain}/oauth2/authorize?"
        + urlencode({
            "response_type": "code",
            "client_id": settings.cognito_client_id,
            "redirect_uri": redirect_uri,
            "scope": "openid email",
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        })
    )

    # Start a temporary local callback server.
    with HTTPServer(
        ("127.0.0.1", 3000),
        CallbackHandler,
    ) as server:

        server.timeout = 1

        print("Opening Cognito login page...")
        webbrowser.open(authorize_url)

        deadline = time.monotonic() + 180

        while (
            not callback_result
            and time.monotonic() < deadline
        ):
            server.handle_request()

    if "code" not in callback_result:
        raise RuntimeError(
            "No valid authorization code received"
        )

    print("Authorization code received")

    with httpx.Client(timeout=15) as client:

        # Exchange authorization code for tokens.
        response = client.post(
            f"{domain}/oauth2/token",
            data={
                "grant_type": "authorization_code",
                "client_id": settings.cognito_client_id,
                "redirect_uri": redirect_uri,
                "code": callback_result["code"],
                "code_verifier": code_verifier,
            },
        )

        response.raise_for_status()

        access_token = response.json()["access_token"]

        print("Access token received")

        headers = {
            "Authorization": f"Bearer {access_token}"
        }

        # Provision the authenticated user.
        first = client.post(
            "http://127.0.0.1:8000/api/v1/users/me",
            headers=headers,
        )

        first.raise_for_status()

        # Repeat provisioning to test idempotency.
        second = client.post(
            "http://127.0.0.1:8000/api/v1/users/me",
            headers=headers,
        )

        second.raise_for_status()

        # Retrieve the existing user.
        profile = client.get(
            "http://127.0.0.1:8000/api/v1/users/me",
            headers=headers,
        )

        profile.raise_for_status()

        # Verify that all operations reference the same user.
        assert first.json()["id"] == second.json()["id"]
        assert first.json()["id"] == profile.json()["id"]

        print("Cognito authentication successful")
        print("User provisioning successful")
        print("Repeated provisioning returned the same user")
        print("User profile:", profile.json())

        # Create a conversation.
        conversation = client.post(
            "http://127.0.0.1:8000/api/v1/conversations",
            headers=headers,
        )

        conversation.raise_for_status()

        conversation_id = conversation.json()["id"]

        print("Conversation created:", conversation_id)

        message_url = (
            "http://127.0.0.1:8000/api/v1/conversations/"
            f"{conversation_id}/messages"
        )

        payload = {
            "client_message_id": str(uuid4()),
            "content": (
                "Buongiorno, vorrei richiedere "
                "un prestito di 15.000 euro."
            ),
        }

        # Send the first customer message.
        message = client.post(
            message_url,
            headers=headers,
            json=payload,
        )

        message.raise_for_status()

        print("Message successfully saved:", message.json())

        # Repeat the same submission.
        repeated = client.post(
            message_url,
            headers=headers,
            json=payload,
        )

        repeated.raise_for_status()

        assert message.json()["id"] == repeated.json()["id"]

        print("Message idempotency verified")

        # Retrieve conversation history.
        history = client.get(
            message_url,
            headers=headers,
        )

        history.raise_for_status()

        messages = history.json()["messages"]

        assert len(messages) == 1
        assert messages[0]["id"] == message.json()["id"]
        assert messages[0]["content"] == payload["content"]
        assert messages[0]["sender"] == "customer"

        print("Conversation history:", messages)

        print("End-to-end communication test successful")



if __name__ == "__main__":
    main()
