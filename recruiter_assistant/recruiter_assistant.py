"""Recruiter Outreach Assistant (no LinkedIn login, no scraping).

posts.txt : paste posts copied by you. Separate posts with a line: ---
            First line of each post: Posted: 5h   (or 30m / 1d)
template.txt : first line 'Subject: ...', then the email body.
               You can use {role} and {email}.
Run:  python recruiter_assistant.py          (preview only, sends nothing)
      python recruiter_assistant.py --send   (asks y/n before every email)
"""
import csv, getpass, os, re, smtplib, sys
from datetime import datetime
from email.message import EmailMessage

KEYWORDS = ["java developer", "c2c", "bench", "sales", "w2", "full-time", "full time", "hotlist"]
STATES = ("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT "
          "NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC").split()
US_RE = re.compile(r"\b(USA|U\.S\.|US|United States)\b|,\s*(" + "|".join(STATES) + r")\b")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
AGE_RE = re.compile(r"^\s*posted:\s*(\d+)\s*([mhd])", re.I)
DAILY_LIMIT = 20
LOG = "sent_log.csv"


def within_24h(post):
    m = AGE_RE.search(post)
    if not m:
        return False
    hours = int(m[1]) * {"m": 1 / 60, "h": 1, "d": 24}[m[2].lower()]
    return hours <= 24


def parse(text):
    found = {}
    for post in re.split(r"^\s*---\s*$", text, flags=re.M):
        low = post.lower()
        if "java" not in low or not within_24h(post) or not US_RE.search(post):
            continue
        hits = [k for k in KEYWORDS if re.search(r"\b" + re.escape(k) + r"\b", low)]
        kind = "Hotlist/Bench" if ("hotlist" in low or "bench" in low) else "Job"
        for email in EMAIL_RE.findall(post):
            email = email.lower().rstrip(".")
            row = {"email": email, "role": "Java Developer", "type": kind,
                   "score": len(hits), "keywords": ", ".join(hits)}
            if email not in found or row["score"] > found[email]["score"]:
                found[email] = row
    return sorted(found.values(), key=lambda r: -r["score"])


def read_log():
    if not os.path.exists(LOG):
        return []
    with open(LOG, newline="") as f:
        return list(csv.reader(f))


def main():
    with open("posts.txt", encoding="utf-8") as f:
        rows = parse(f.read())
    with open("template.txt", encoding="utf-8") as f:
        first, body = f.read().split("\n", 1)
    subject = first.replace("Subject:", "").strip()

    with open("recruiters.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ["email", "role", "type", "score", "keywords"])
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} recruiter emails saved to recruiters.csv")
    for r in rows:
        print(f"  {r['email']}  [{r['type']}]  score={r['score']}")

    if "--send" not in sys.argv:
        print("Preview only. Use --send to send.")
        return

    log = read_log()
    done = {x[0] for x in log}
    today = datetime.now().date().isoformat()
    count = sum(x[1].startswith(today) for x in log)
    sender = input("Your Gmail: ").strip()
    password = getpass.getpass("Gmail App Password: ")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(sender, password)
        for r in rows:
            if count >= DAILY_LIMIT:
                print("Daily limit reached.")
                break
            if r["email"] in done or r["type"] != "Job":
                continue
            msg = EmailMessage()
            msg["From"], msg["To"] = sender, r["email"]
            msg["Subject"] = subject.replace("{role}", r["role"])
            msg.set_content(body.replace("{role}", r["role"]).replace("{email}", r["email"]))
            print("\nTo:", r["email"], "\nSubject:", msg["Subject"], "\n" + msg.get_content())
            if input("Send? (y/n): ").lower() != "y":
                continue
            smtp.send_message(msg)
            count += 1
            with open(LOG, "a", newline="") as f:
                csv.writer(f).writerow([r["email"], datetime.now().isoformat()])
            print("Sent.")


if __name__ == "__main__":
    main()
