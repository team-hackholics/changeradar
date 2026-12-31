"""Checks that a value from the AI is really in the line it quoted. No AI here.

If a check fails, the field becomes unclear and the office is asked. So when we are not sure, we say no.
"""

import re
from datetime import date, datetime

BRANCHES = ["Computer", "IT", "Electronics", "Mechanical"]
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
# Only real month names, because "semester 5 marksheet" is not 5 March.
_MONTH = (
    r"(?<![a-z])(jan(?=uary\b|\b)|feb(?=ruary\b|\b)|mar(?=ch\b|\b)|apr(?=il\b|\b)|may(?=\b)|jun(?=e\b|\b)|jul(?=y\b|\b)"
    r"|aug(?=ust\b|\b)|sep(?=t\b|tember\b|\b)|oct(?=ober\b|\b)|nov(?=ember\b|\b)|dec(?=ember\b|\b))[a-z]*\.?"
)
# Words that may follow a branch without making it a different one. "Computer Science" is not our "Computer".
_AFTER_BRANCH = "engineering|branch|branches|department|departments|student|students|only|can|may|are|is"


# If a line ends like this, or the next one starts like this, the sentence goes on.
_GOES_ON = re.compile(r"(?:[,&/-]|\b(?:and|or|by|to))$", re.I)
_CONTINUES = re.compile(r"[a-z]|[AP]\.?M\b")


def full_sentences(quote: str, page: str) -> list[str]:
    """The whole sentence around the quote, for each place where the page has it.

    The AI sometimes cuts a line short: "Minimum CGPA: 7" instead of "Minimum CGPA: 7.5".
    """
    lines = [" ".join(line.split()) for line in page.splitlines() if line.strip()]
    text, starts, ends = " ".join(lines), [], []
    for line in lines:
        starts.append(ends[-1] + 1 if ends else 0)
        ends.append(starts[-1] + len(line))

    found, start = [], text.find(quote)
    while start != -1:
        end = start + len(quote)
        first = max(number for number, begin in enumerate(starts) if begin <= start)
        last = min(number for number, finish in enumerate(ends) if finish >= end)
        while first > 0 and (_GOES_ON.search(lines[first - 1]) or _CONTINUES.match(lines[first])):
            first -= 1
        while last + 1 < len(lines) and (_GOES_ON.search(lines[last]) or _CONTINUES.match(lines[last + 1])):
            last += 1
        before = re.split(r"(?<=[.!?])\s", text[starts[first] : start])[-1]
        after = re.match(r".*?(?:[.!?](?=\s)|$)", text[end : ends[last]])[0] if quote[-1:] not in ".!?" or text[end : end + 1].strip() else ""
        found.append(before + quote + after)
        start = text.find(quote, start + 1)
    return found


def dates_in(text: str) -> set[tuple[int, int, int | None]]:
    """Every (day, month, year) in the text. The year is None if it is not written."""
    text, found = text.lower(), set()

    def add(day, month, year):
        month = MONTHS.index(month) + 1 if month in MONTHS else int(month)
        year = int(year) + (2000 if len(year) == 2 else 0) if year else None
        found.add((int(day), month, year))

    for year, month, day in re.findall(r"\b(\d{4})-(\d{2})-(\d{2})\b", text):
        add(day, month, year)
    # Indian order, so 05/01/2027 is 5 January.
    for day, month, year in re.findall(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{4}|\d{2})\b", text):
        add(day, month, year)
    for day, month, year in re.findall(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?[\s-]*(?:of\s+)?{_MONTH}(?:[,\s-]+(\d{{4}})\b)?", text):
        add(day, month, year)
    for month, day, year in re.findall(rf"\b{_MONTH}\s*(\d{{1,2}})(?:st|nd|rd|th)?\b(?!:)(?:,?\s+(\d{{4}})\b)?", text):
        add(day, month, year)
    return found


def times_in(text: str) -> set[tuple[int, int]]:
    """Every (hour, minute) in the text. "5:00" alone is 5 in the morning, so we never guess PM."""
    text = re.sub(r"\b([ap])\.?\s?m\b\.?", r"\1m", text.lower())
    found = set()
    for hour, minute, half in re.findall(r"\b(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm)\b", text):
        found.add((int(hour) % 12 + (12 if half == "pm" else 0), int(minute or 0)))
    for hour, minute in re.findall(r"\b(\d{1,2}):(\d{2})\b(?!\s*(?:am|pm))", text):
        found.add((int(hour), int(minute)))
    for hour, minute in re.findall(r"\b(\d{2})(\d{2})\s*(?:hrs|hours)\b", text):
        found.add((int(hour), int(minute)))
    if "noon" in text.replace("afternoon", ""):
        found.add((12, 0))
    if "midnight" in text:
        found |= {(0, 0), (23, 59)}
    return found


def _moment(line: str, value: str, notice_date: date | None) -> bool:
    moment = datetime.fromisoformat(value)
    if (moment.hour, moment.minute) not in times_in(line):
        return False
    for day, month, year in dates_in(line):
        if (day, month) != (moment.day, moment.month):
            continue
        if year:
            return year == moment.year
        # No year in the line: it must be the next such date after the notice.
        return notice_date is None or 0 <= (moment.date() - notice_date).days <= 366
    return False


def _branches(line: str, value: list[str]) -> bool:
    if re.search(r"\b(all|every|any)\s+(the\s+)?branch", line, re.I):
        # "All branches except IT" also names a branch, so we ask.
        return set(value) == set(BRANCHES) and not _named(line)
    if re.search(r"\b(except|excluding|not|other than|no longer)\b", line, re.I):
        return False
    return _named(line) == set(value)


def _named(line: str) -> set[str]:
    """Our branches that the line names. A longer name, such as Computer Science, gives no match for the line."""
    found = set()
    for branch in BRANCHES:
        # "it" is also a normal word, so IT must be in capitals.
        flags = 0 if branch == "IT" else re.I
        for match in re.finditer(rf"\b{branch}\b", line, flags):
            after = re.match(r"\s+(?:(?:and|or|&)\s+)?([A-Za-z]+)", line[match.end() :])
            known = after and re.fullmatch(f"{_AFTER_BRANCH}|and|or|{'|'.join(BRANCHES)}", after[1], re.I)
            if after and not known and (after[1][0].isupper() or after[1].lower() in {"science", "telecommunication"}):
                return set()
            found.add(branch)
    return found


# Words around a list of documents. Any other word may be a document that the AI left out.
_AROUND_DOCUMENTS = set(
    """a an the all and or with along also plus as well of for to by before on in at till until from is are be
    must should shall need needs have has required require following please kindly
    applicant candidate student eligible interested selected their your his her who apply applying
    submit submitted bring upload uploaded send provide attach carry document copy copies
    last date deadline latest updated new online portal placement cell office college
    monday tuesday wednesday thursday friday saturday sunday noon midnight""".split()
)
_DATES_AND_TIMES = re.compile(
    rf"\b\d{{1,2}}[:.]\d{{2}}\s*(?:[ap]\.?m\b\.?)?|\b\d{{1,2}}\s*[ap]\.?m\b\.?|\b\d{{1,4}}[/.-]\d{{1,2}}[/.-]\d{{1,4}}\b"
    rf"|\b\d{{1,2}}(?:st|nd|rd|th)?\s+(?:of\s+)?{_MONTH}(?:,?\s*\d{{4}}\b)?|\b{_MONTH}\s+\d{{1,2}}(?:st|nd|rd|th)?\b(?:,?\s*\d{{4}}\b)?",
    re.I,
)


def _documents(line: str, value: list[str]) -> bool:
    """Every document must be in the line, and the line must not name anything else. A plural is fine."""
    listed = {word for item in value for word in _words(item)}
    in_line = _words(line)
    left_over = _words(_DATES_AND_TIMES.sub(" ", line)) - listed - _AROUND_DOCUMENTS
    return listed <= in_line and not left_over


def _words(text: str) -> set[str]:
    return {word.removesuffix("s") if len(word) > 3 else word for word in re.findall(r"[a-z0-9]+", text.lower())}


def _income(line: str, value: int) -> bool:
    """Accepts 2,50,000 and 2.5 lakh, but not an income for a month."""
    if re.search(r"month|\bp\.?\s?m\b", line, re.I):
        return False
    numbers = _numbers(line.replace(",", ""))
    in_lakh = re.search(r"lakh|lac|lpa", line, re.I) and any(round(number * 100_000) == value for number in numbers)
    return value in numbers or bool(in_lakh)


def _fee(line: str, value: int) -> bool:
    """The line must have one amount only. With a late fee next to it, a person has to say which one counts."""
    line = line.replace(",", "")
    amounts = re.findall(r"(?:₹|\b(?:rs|inr|rupees)\.?)\s*(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?)\s*(?:/-|rupees\b)", line, re.I)
    if amounts:
        return {float(before or after) for before, after in amounts} == {value}
    return _numbers(_DATES_AND_TIMES.sub(" ", line)) == {value}


def _numbers(text: str) -> set[float]:
    return {float(number) for number in re.findall(r"\d+(?:\.\d+)?", text)}


def is_in_line(line: str, field: str, value, notice_date: date | None = None) -> bool:
    if field in {"deadline", "exam_time"}:
        return _moment(line, value, notice_date)
    if field == "reporting_time":
        return tuple(map(int, value.split(":"))) in times_in(line)
    if field == "min_cgpa":
        return value in _numbers(line)
    if field == "max_income":
        return _income(line, value)
    if field == "fee":
        return _fee(line, value)
    if field == "branches":
        return _branches(line, value)
    if field == "documents":
        return _documents(line, value)
    return value.lower() in line.lower()  # subject and hall
