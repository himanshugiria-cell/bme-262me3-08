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
BATCH_SIZE = 50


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


def parse_recipients(value):
    recipients = {}
    for entry in re.split(r"[,;\n]+", value):
        address = entry.strip()
        if address:
            recipients.setdefault(address.casefold(), address)
    return list(recipients.values())


def message(course, assignment, sender, to):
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
    msg["From"] = sender
    msg["Reply-To"] = sender
    msg["To"] = to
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
    assignments = [None] if manual else additions()
    if not assignments:
        print("No new notifiable assignments.")
        return
    course = json.loads(Path("data/course-config.json").read_text())
    sender = os.environ["SMTP_USER"].strip()
    recipients = [sender] if manual else parse_recipients(os.environ["CLASS_RECIPIENTS"])
    if not recipients:
        raise ValueError("Class recipients missing")
    to = recipients[0] if len(recipients) == 1 else sender
    messages = [message(course, assignment, sender, to) for assignment in assignments]
    refused_any = False
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ssl.create_default_context(), timeout=30) as smtp:
        smtp.login(sender, os.environ["SMTP_APP_PASSWORD"])
        for msg in messages:
            for batch_number, start in enumerate(range(0, len(recipients), BATCH_SIZE), 1):
                batch = recipients[start:start + BATCH_SIZE]
                print(f"Batch {batch_number}: {len(batch)} recipient(s)")
                # The envelope carries the recipient list. Only the To header is visible.
                try:
                    refused = smtp.send_message(msg, from_addr=sender, to_addrs=batch)
                except smtplib.SMTPRecipientsRefused:
                    refused_any = True
                else:
                    refused_any |= bool(refused)
    if refused_any:
        raise RuntimeError("SMTP refused one or more recipients")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        raise SystemExit("Notification failed. Check assignment data, repository secrets and Gmail delivery settings.") from None
