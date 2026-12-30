import urllib.parse
from typing import Dict, Any, Tuple
from tools.browser_control import browser_control
from core.logger import ara_logger

class EmailAssistant:
    """Manages drafting and safe preparation of emails with approval controls."""

    def prepare_email_draft(self, recipient: str, subject: str = "", body: str = "", attachment: str = None) -> Tuple[bool, Dict[str, Any]]:
        """
        Prepare an email draft and open the visible compose window for user review.
        Requires explicit user approval before final dispatch.
        """
        if not recipient:
            return False, {"error": "Recipient email address is required. Please specify who to email."}

        ara_logger.info(f"Preparing email draft for: {recipient}")
        encoded_to = urllib.parse.quote(recipient)
        encoded_su = urllib.parse.quote(subject or "Report from ARA Assistant")
        encoded_body = urllib.parse.quote(body or "Hello,\n\nPlease find attached the requested report.\n\nBest regards,\nSent via ARA Assistant")

        # Open Gmail compose directly in visible browser window
        gmail_compose_url = f"https://mail.google.com/mail/?view=cm&fs=1&to={encoded_to}&su={encoded_su}&body={encoded_body}"
        
        opened, msg = browser_control.open_browser(gmail_compose_url)
        draft_info = {
            "recipient": recipient,
            "subject": subject or "Report from ARA Assistant",
            "body": body or "Please find attached the requested report.",
            "attachment": attachment,
            "preview_url": gmail_compose_url,
            "opened": opened,
            "message": "Draft opened in visible browser. Explicit confirmation is required to proceed with sending."
        }
        return opened, draft_info

email_assistant = EmailAssistant()
