"""चलाएँ: python app.py  फिर browser में http://127.0.0.1:8000 खोलें।"""
import html, re, smtplib, time, webbrowser
from email.message import EmailMessage
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs
import inbox
import match
import recruiter_assistant as ra

FORM = """<meta charset=utf-8><meta name=viewport content="width=device-width">
<style>body{font-family:sans-serif;max-width:700px;margin:auto;padding:16px}
input,textarea{width:100%;margin:6px 0;padding:8px}input[type=checkbox]{width:auto}
td,th{border:1px solid #ccc;padding:6px}button{padding:12px 24px}</style>
<h2>Recruiter Assistant</h2><form method=post>
<button name=demo value=1>Demo खोज (नकली posts)</button>
<button name=mail value=1>मेरे Gmail से खोजें (नीचे Gmail और App Password भरें)</button><br>
ज़रूरी शब्द (comma से अलग)<input name=need value="java, c2c">
Posts (हर post में 'Posted: 3h', बीच में ---)<textarea name=posts rows=10></textarea>
Email का विषय<input name=subject value="Application for Java Developer">
Email<textarea name=body rows=5></textarea>
<label><input type=checkbox name=auto> अपने-आप email भेजो (एक बार में अधिकतम 20)</label>
<input name=sender placeholder="आपका Gmail"><input name=pw type=password placeholder="Gmail App Password">
<button>शुरू करो</button>
<h3>Resume मिलान</h3>Skills (comma से अलग)<input name=skills value="java, spring boot, sql, aws">
<textarea name=cv1 rows=3 placeholder="Candidate 1 का resume"></textarea>
<textarea name=cv2 rows=3 placeholder="Candidate 2 का resume"></textarea>
<textarea name=cv3 rows=3 placeholder="Candidate 3 का resume"></textarea>
<button name=cv value=1>मिलान करो</button></form>"""


FREE = ("gmail.com", "yahoo.com", "hotmail.com", "outlook.com")
BAD = ("fee", "payment", "bank", "ssn", "passport", "aadhaar")


def trust(email, posts):
    text = " ".join(p for p in posts if email in p.lower()).lower()
    bad = [w for w in BAD if re.search(r"\b" + w + r"s?\b", text)]
    if bad:
        return "🔴 बचिए", "post में " + ", ".join(bad) + " का ज़िक्र"
    if email.split("@")[1] in FREE:
        return "🟡 जाँचिए", "निजी email पता, कंपनी का नहीं"
    return "🟢 ठीक लगता है", "कंपनी जैसा पता, कोई चेतावनी शब्द नहीं"


def summary(marks):
    cards = "".join(
        f"<span style='display:inline-block;border:2px solid #ccc;border-radius:10px;padding:10px;margin:4px'>"
        f"{c} <b>{sum(v[0].startswith(c) for v in marks.values())}</b></span>" for c in "🟢🟡🔴")
    old = [x[0] for x in ra.read_log()
           if (ra.datetime.now() - ra.datetime.fromisoformat(x[1])).days >= 3]
    due = ", ".join(html.escape(e) for e in dict.fromkeys(old)) or "कोई नहीं"
    return f"<div>{cards}</div><p>⏰ Follow-up (3+ दिन पहले भेजे, जवाब खुद जाँचें): {due}</p>"


def matches(d):
    docs = {}
    for i in (1, 2, 3):
        if d.get(f"cv{i}", "").strip():
            docs[f"Candidate {i}"] = d[f"cv{i}"]
    rows = "".join(
        f"<tr><td>{name}<td><progress max=100 value={score}></progress> {score}%"
        f"<td>{html.escape(', '.join(have)) or '-'}<td>{html.escape(', '.join(missing)) or '-'}"
        for score, name, have, missing in match.rank(d.get("skills", ""), docs))
    return f"<h3>सबसे उपयुक्त candidate</h3><table><tr><th>नाम<th>मिलान<th>है<th>नहीं{rows}</table>"


SKILLS = "java, spring boot, microservices, sql, aws, azure, react, angular, kafka, docker".split(", ")


def jobmatch(posts):
    docs = {}
    for path in match.glob.glob("resumes/*.txt"):
        with open(path, encoding="utf-8") as f:
            docs[match.os.path.basename(path)] = f.read()
    rows = ""
    for p in posts:
        low = p.lower()
        need = [k for k in SKILLS if re.search(r"(?<!\w)" + k + r"(?!\w)", low)]
        found = ra.EMAIL_RE.search(p)
        if not (need and found and docs and ra.parse(p)):
            continue
        email = found[0].rstrip(".").lower()
        if ra.parse(p)[0]["type"] != "Job" or trust(email, [p])[0].startswith("🔴"):
            continue
        score, name, have, missing = match.rank(", ".join(need), docs)[0]
        if score:
            rows += (f"<tr><td>{html.escape(email)}<td>{', '.join(need)}<td>{html.escape(name)} ({score}%)"
                     f"<td>{', '.join(missing) or '-'}")
    return f"<h3>किस job के लिए कौन</h3><table><tr><th>Job<th>माँगी skills<th>सबसे सही<th>कमी{rows}</table>"


def run(d):
    start = time.perf_counter()
    if d.get("demo"):
        with open("posts.txt", encoding="utf-8") as f:
            d = {"need": "java", "posts": f.read()}
    if d.get("mail"):
        d["posts"] = inbox.fetch(d.get("sender", ""), d.get("pw", ""))
    need = [w.strip().lower() for w in d.get("need", "").split(",") if w.strip()]
    posts = re.split(r"^\s*---\s*$", d.get("posts", "").replace("\r", ""), flags=re.M)
    keep = [p for p in posts if all(w in p.lower() for w in need)]
    rows = ra.parse("\n---\n".join(keep))
    took = time.perf_counter() - start
    done = {x[0] for x in ra.read_log()}
    marks = {r["email"]: trust(r["email"], keep) for r in rows}
    status = {r["email"]: "पहले भेजा जा चुका" if r["email"] in done else "तैयार" for r in rows}
    if d.get("auto"):
        todo = [r["email"] for r in rows if r["type"] == "Job" and r["email"] not in done
                and (marks[r["email"]][0].startswith("🟢") or r["email"] == d.get("sender", "").strip().lower())]
        today = ra.datetime.now().date().isoformat()
        left = max(0, ra.DAILY_LIMIT - sum(x[1].startswith(today) for x in ra.read_log()))
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
            s.login(d["sender"], d["pw"])
            for e in todo[:left]:
                m = EmailMessage()
                m["From"], m["To"], m["Subject"] = d["sender"], e, d["subject"]
                m.set_content(d["body"])
                s.send_message(m)
                with open(ra.LOG, "a", newline="") as f:
                    ra.csv.writer(f).writerow([e, ra.datetime.now().isoformat()])
                status[e] = "भेज दिया"
    table = "".join(
        f"<tr><td>{html.escape(r['email'])}<td>{r['type']}<td>{r['score']}<td>{status[r['email']]}<td>{marks[r['email']][0]}<td>{marks[r['email']][1]}"
        for r in rows)
    return (f"<p><b>{len(posts)} posts {took:.3f} सेकंड में जाँचीं, {len(rows)} email मिले।</b></p>" + summary(marks) + jobmatch(keep) +
            f"<table><tr><th>Email<th>प्रकार<th>अंक<th>स्थिति<th>भरोसा<th>वजह{table}</table>")


class H(BaseHTTPRequestHandler):
    def page(self, extra=""):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write((FORM + extra).encode())

    def do_GET(self):
        self.page()

    def do_POST(self):
        raw = self.rfile.read(int(self.headers["Content-Length"])).decode()
        d = {k: v[0] for k, v in parse_qs(raw).items()}
        try:
            if d.get("auto") and not (d.get("subject") and d.get("body", "").strip()):
                raise ValueError("विषय और email दोनों भरें")
            self.page(matches(d) if d.get("cv") else run(d))
        except Exception as e:
            self.page(f"<p>गड़बड़: {html.escape(str(e))}</p>")


if __name__ == "__main__":
    webbrowser.open("http://127.0.0.1:8000")
    HTTPServer(("127.0.0.1", 8000), H).serve_forever()
