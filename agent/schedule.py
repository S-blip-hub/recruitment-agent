"""Find a free time in the recruiter's calendar and write an invite that Google Calendar, Outlook and Apple Calendar can open."""
import re, uuid
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

ZONE = ZoneInfo("Asia/Kolkata")
DAY, LUNCH = (time(10), time(18)), (time(13), time(14))
MINUTES, GAP, PER_DAY = 45, 15, 4


def busy_from_ics(text: str) -> list[tuple[datetime, datetime]]:
    """Busy periods from a calendar export. All-day events block the whole day."""
    text, out = re.sub(r"\r?\n[ \t]", "", text), []
    for event in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", text, re.S):
        if "TRANSP:TRANSPARENT" in event:
            continue
        ends = []
        for key in ("DTSTART", "DTEND"):
            m = re.search(rf"^{key}([^:\r\n]*):(\d{{8}})(?:T(\d{{6}})(Z?))?", event, re.M)
            if not m:
                break
            tz = re.search(r"TZID=([^;:]+)", m[1])
            zone = timezone.utc if m[4] else ZoneInfo(tz[1]) if tz else ZONE
            ends.append(datetime.strptime(m[2] + (m[3] or "000000"), "%Y%m%d%H%M%S").replace(tzinfo=zone).astimezone(ZONE))
        if len(ends) == 2 and ends[1] > ends[0]:
            out.append((ends[0], ends[1]))
    return out


def free_slots(busy: list, start: datetime, count: int = 3, held: list = ()) -> list[datetime]:
    """The next free starts on weekdays, with a gap around meetings, no lunch hour and at most four interviews a day.
    `held` are interviews already offered to other candidates, so nobody is double-booked."""
    length, gap, out, day = timedelta(minutes=MINUTES), timedelta(minutes=GAP), [], start.astimezone(ZONE).date()
    taken = list(busy) + [(h, h + length) for h in held]
    for n in range(30):
        d = day + timedelta(days=n)
        if d.weekday() > 4:
            continue
        booked = sum(h.astimezone(ZONE).date() == d for h in held)
        t = datetime.combine(d, DAY[0], ZONE)
        while t + length <= datetime.combine(d, DAY[1], ZONE) and booked < PER_DAY:
            lunch = (datetime.combine(d, LUNCH[0], ZONE), datetime.combine(d, LUNCH[1], ZONE))
            clear = all(t + length + gap <= a or b + gap <= t for a, b in taken) and (t + length <= lunch[0] or t >= lunch[1])
            if clear and t > start:
                out.append(t)
                if len(out) == count:
                    return out
                t += length + gap
            else:
                t += timedelta(minutes=15)
    return out


def invite(title: str, start: datetime, email: str, organiser: str, notes: str = "") -> str:
    safe = lambda s: re.sub(r"([,;\\])", r"\\\1", s).replace("\n", "\\n")
    stamp = lambda d: d.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Recruitment Agent//EN", "METHOD:REQUEST", "BEGIN:VEVENT", f"UID:{uuid.uuid4()}",
             f"DTSTAMP:{stamp(datetime.now(timezone.utc))}", f"DTSTART:{stamp(start)}", f"DTEND:{stamp(start + timedelta(minutes=MINUTES))}",
             f"SUMMARY:{safe(title)}", f"DESCRIPTION:{safe(notes)}", f"ORGANIZER:mailto:{organiser}", f"ATTENDEE;RSVP=TRUE:mailto:{email}", "END:VEVENT", "END:VCALENDAR"]
    fold = lambda s: "\r\n ".join([s[:74]] + [s[i:i + 73] for i in range(74, len(s), 73)])
    return "\r\n".join(map(fold, lines)) + "\r\n"


def message(kind: str, name: str, role: str, slots: list[datetime] = ()) -> str:
    """Fixed wording: a model never writes to a candidate."""
    first = name.split()[0]
    if kind == "interview":
        when = "\n".join(f"- {s.astimezone(ZONE):%A %d %B, %H:%M} IST" for s in slots)
        return f"Dear {first},\n\nThank you for applying for the {role} role. We would like to speak with you for {MINUTES} minutes. Please reply with the time that suits you:\n\n{when}\n\nIf none of these work, tell us what does.\n"
    return f"Dear {first},\n\nThank you for applying for the {role} role and for the time you put into it. We will not be taking your application further this time. If you would like to know why, reply to this message and a person will answer.\n"
