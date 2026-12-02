"""Notify once per new assignment in a main-branch push. Manual tests go to sender."""
import html
import json
import os
from pathlib import Path
import re
import smtplib
import ssl
import subprocess
from datetime import datetime
from email.message import EmailMessage
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

PATH = "data/assignments.json"


def records(revision):
    tree = subprocess.check_output(["git", "ls-tree", revision, "--", PATH])
    if not tree:
        return []
    return json.loads(subprocess.check_output(["git", "show", f"{revision}:{PATH}"]))


def additions():
    before = os.environ.get("BEFORE")
    if not before:
        before = "HEAD~1" if subprocess.check_output(["git", "rev-list", "--parents", "-n1", "HEAD"]).split()[1:] else None
    previous = records(before) if before and before.strip("0") else []
    known = {a["id"] for a in previous}
    result = []
    for a in records("HEAD"):
        if a["id"] not in known and a["notify"] is True:
            result.append(a)
        known.add(a["id"])
    return result


def message(course, assignment, sender):
    subject = f'[{course["courseCode"]} | {course["section"]}]'
    portal = course["siteUrl"]
    if assignment:
        a = assignment
        if not re.fullmatch(r"assets/assignments/[\w.-]+\.(pdf|docx|zip)", a["filePath"], re.I):
            raise ValueError("Invalid assignment path")
        deadline = datetime.fromisoformat(a["dueDate"].replace("Z", "+00:00")).astimezone(ZoneInfo("Asia/Kolkata"))
        subject += " New Assignment Released: " + a["title"]
        lines = [a["title"], "Submission deadline: " + deadline.strftime("%d %B %Y, %I:%M %p IST"),
                 "Instructions: " + (a["notes"] or "No additional instructions.")]
        links = [("Download assignment", urljoin(portal, a["filePath"]))]
    else:
        subject += " SMTP delivery test"
        lines = ["This sender-only test confirms the course mail workflow can deliver email."]
        links = []
    links.append(("Course portal", portal))
    msg = EmailMessage()
    msg["From"] = msg["To"] = sender
    msg["Subject"] = subject
    msg.set_content("\n\n".join(lines + [f"{label}: {url}" for label, url in links]))
    paragraphs = "".join("<p>" + html.escape(line).replace("\n", "<br>") + "</p>" for line in lines)
    anchors = "".join(f'<p><a href="{html.escape(url, quote=True)}">{label}</a></p>' for label, url in links)
    msg.add_alternative(paragraphs + anchors, subtype="html")
    return msg


def main():
    manual = os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
    if not manual and os.environ.get("ATTEMPT", "1") != "1":
        print("Push rerun skipped to prevent duplicate email.")
        return
    batch = [None] if manual else additions()
    if not batch:
        print("No new notifiable assignments.")
        return
    course = json.loads(Path("data/course-config.json").read_text())
    sender = os.environ["SMTP_USER"].strip()
    recipients = [] if manual else [s.strip() for s in os.environ["CLASS_RECIPIENTS"].split(",") if s.strip()]
    if not manual and not recipients:
        raise ValueError("Class recipients missing")
    messages = [message(course, a, sender) for a in batch]
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ssl.create_default_context(), timeout=30) as smtp:
        smtp.login(sender, os.environ["SMTP_APP_PASSWORD"])
        for msg in messages:
            if recipients:
                msg["Bcc"] = ", ".join(recipients)
            # send_message strips Bcc from the wire and uses the envelope for delivery.
            refused = smtp.send_message(msg)
            if refused:
                raise RuntimeError("Partial delivery")
    print("SMTP accepted the message(s).")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        raise SystemExit("Notification failed. Check assignment data, repository secrets and Gmail delivery settings.") from None
