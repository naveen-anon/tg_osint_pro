import requests, os, re
from bs4 import BeautifulSoup
from rich import print
from rich.panel import Panel
from datetime import datetime

# ================= CONFIG =================
DEV_NAME = "naveen_anon"
REPORT_DIR = "reports"
os.makedirs(REPORT_DIR, exist_ok=True)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Android 13; Mobile)"
}

COUNTRY_CODES = {
    "91": "India",
    "1": "USA / Canada",
    "44": "UK",
    "92": "Pakistan",
    "880": "Bangladesh",
    "971": "UAE"
}

# ================= CORE =================
def banner():
    print(Panel.fit(f"""
[bold cyan]TELEGRAM OSINT PRO TOOLKIT[/bold cyan]

[bold yellow]Mobile / Termux | No API[/bold yellow]
[bold green]Developer:[/bold green] {DEV_NAME}
""", border_style="cyan"))

def fetch(url):
    try:
        r = requests.get(url, headers=HEADERS, timeout=10)
        return r if r.status_code == 200 else None
    except:
        return None

# ================= USERNAME CHECK =================
def check_username(username):
    r = fetch(f"https://t.me/{username}")
    return "AVAILABLE" if not r else "TAKEN"

# ================= PHONE OSINT =================
def extract_phone_numbers(text):
    if not text:
        return []
    patterns = [
        r"\+?\d{1,3}[\s\-]?\d{6,14}",
        r"\b\d{10}\b"
    ]
    nums = set()
    for p in patterns:
        for m in re.findall(p, text):
            nums.add(m.strip())
    return list(nums)

def detect_country(number):
    n = number.replace("+", "").replace(" ", "")
    for code, country in COUNTRY_CODES.items():
        if n.startswith(code):
            return country
    return "Unknown"

def whatsapp_check(number):
    return f"https://wa.me/{number.replace('+','').replace(' ','')}"

def pivot_links(number):
    q = number.replace(" ", "")
    return {
        "Google": f"https://www.google.com/search?q={q}",
        "Truecaller": f"https://www.truecaller.com/search/in/{q}"
    }

def confidence_score(count, bio=False):
    if bio and count >= 1:
        return "HIGH"
    if count > 1:
        return "HIGH"
    if count == 1:
        return "MEDIUM"
    return "LOW"

def osint_notes(username, numbers, score):
    return f"""
Target            : @{username}
Numbers Found     : {len(numbers)}
Confidence Level  : {score}
Source            : Public Telegram Bio / Messages
Method            : Passive OSINT
Legality          : Publicly disclosed information only
"""

# ================= USER OSINT =================
def user_osint(username):
    r = fetch(f"https://t.me/{username}")
    if not r:
        print("[red]User not found / private[/red]")
        return None

    soup = BeautifulSoup(r.text, "lxml")
    name = soup.find("div", class_="tgme_page_title")
    bio = soup.find("div", class_="tgme_page_description")
    photo = soup.find("img", class_="tgme_page_photo_image")

    bio_text = bio.text.strip() if bio else ""
    phones = extract_phone_numbers(bio_text)

    data = {
        "username": username,
        "name": name.text.strip() if name else "N/A",
        "bio": bio_text,
        "photo": photo["src"] if photo else None,
        "phones": phones
    }

    print(Panel.fit(
        f"""
Username : @{username}
Name     : {data['name']}
Bio      : {data['bio']}
Phones   : {phones if phones else "Not Public"}
Photo    : {data['photo']}
""",
        title="USER OSINT",
        border_style="green"
    ))
    return data

# ================= PROFILE PIC =================
def download_photo(url, username):
    if not url:
        return
    img = requests.get(url, headers=HEADERS).content
    path = f"{REPORT_DIR}/{username}_profile.jpg"
    with open(path, "wb") as f:
        f.write(img)
    print(f"[green]Profile photo saved:[/green] {path}")

# ================= CHANNEL SCRAPER =================
def scrape_messages(channel, limit=20):
    r = fetch(f"https://t.me/s/{channel}")
    if not r:
        print("[red]Channel not accessible[/red]")
        return [], []

    soup = BeautifulSoup(r.text, "lxml")
    msgs = soup.find_all("div", class_="tgme_widget_message_text", limit=limit)
    texts = [m.text.strip() for m in msgs if m.text.strip()]

    numbers = []
    for t in texts:
        numbers.extend(extract_phone_numbers(t))

    print(Panel.fit("\n\n".join(texts), title="CHANNEL MESSAGES", border_style="yellow"))
    return texts, list(set(numbers))

# ================= SAVE REPORT =================
def save_report(name, user, messages, phones, notes):
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    txt = f"{REPORT_DIR}/{name}_{ts}.txt"
    html = f"{REPORT_DIR}/{name}_{ts}.html"

    with open(txt, "w") as f:
        f.write(str(user) + "\n" + str(messages) + "\n" + str(phones) + "\n" + notes)

    with open(html, "w") as f:
        f.write(f"<pre>{user}\n{messages}\n{phones}\n{notes}</pre>")

    print(f"[green]Report saved:[/green] {txt}, {html}")

# ================= MAIN =================
def main():
    banner()
    print("""
[1] Full User OSINT
[2] Username Availability Checker
[3] Channel Message Scraper
""")

    ch = input("Select: ").strip()

    if ch == "1":
        u = input("Username: ").strip()
        user = user_osint(u)
        if user:
            if user["photo"]:
                download_photo(user["photo"], u)

            enriched = []
            for n in user["phones"]:
                enriched.append({
                    "number": n,
                    "country": detect_country(n),
                    "whatsapp": whatsapp_check(n),
                    "pivots": pivot_links(n)
                })

            score = confidence_score(len(user["phones"]), bio=True)
            notes = osint_notes(u, user["phones"], score)

            print(Panel.fit(
                f"""
Numbers   : {user['phones']}
Countries : {[e['country'] for e in enriched]}
Confidence: {score}

WhatsApp:
{[e['whatsapp'] for e in enriched]}

Pivots:
{[e['pivots'] for e in enriched]}
""",
                title="PHONE OSINT",
                border_style="red"
            ))

            save_report(u, user, [], enriched, notes)

    elif ch == "2":
        u = input("Username: ").strip()
        print(f"[bold]@{u} → {check_username(u)}[/bold]")

    elif ch == "3":
        c = input("Channel username: ").strip()
        msgs, nums = scrape_messages(c)
        score = confidence_score(len(nums))
        notes = osint_notes(c, nums, score)
        save_report(c, {}, msgs, nums, notes)

    else:
        print("[red]Invalid option[/red]")

if __name__ == "__main__":
    main()
