# -*- coding: utf-8 -*-
"""논문 PDF 파일 이름 변경 — offline Windows desktop application."""
from __future__ import annotations

import os
import re
import logging
import queue
import string
import threading
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from pypdf import PdfReader

APP_TITLE = "논문 PDF 파일 이름 변경"
FORMATS = {
    "normal": "({year}){title}",
    "korean": "({year},{degree},{university}){title}",
    "foreign": "({year},{degree}){title}",
}
VARIABLES = {"year", "title", "degree", "university"}
THRESHOLD = 60
logging.getLogger("pypdf").setLevel(logging.CRITICAL)

# 국내 대학의 통용 약칭. 등록되지 않은 한글 대학명은 '대학교' -> '대'로 변환.
UNIVERSITIES = {
    "서울대학교": "서울대", "부산대학교": "부산대", "한국해양대학교": "한국해양대",
    "국립한국해양대학교": "한국해양대", "목포해양대학교": "목포해양대",
    "국립목포해양대학교": "목포해양대", "인하대학교": "인하대", "울산대학교": "울산대",
    "한국과학기술원": "KAIST", "포항공과대학교": "포항공대",
    "광주과학기술원": "GIST", "대구경북과학기술원": "DGIST",
    "울산과학기술원": "UNIST", "과학기술연합대학원대학교": "UST",
    "경북대학교": "경북대", "경상국립대학교": "경상국립대", "경상대학교": "경상대",
    "전남대학교": "전남대", "전북대학교": "전북대", "충남대학교": "충남대",
    "충북대학교": "충북대", "강원대학교": "강원대", "제주대학교": "제주대",
    "부경대학교": "부경대", "국립부경대학교": "부경대",
    "한국항공대학교": "한국항공대", "한국기술교육대학교": "한국기술교육대",
    "한국교통대학교": "한국교통대", "서울과학기술대학교": "서울과기대",
    "서울시립대학교": "서울시립대", "연세대학교": "연세대", "고려대학교": "고려대",
    "한양대학교": "한양대", "성균관대학교": "성균관대", "서강대학교": "서강대",
    "중앙대학교": "중앙대", "경희대학교": "경희대", "건국대학교": "건국대",
    "동국대학교": "동국대", "홍익대학교": "홍익대", "국민대학교": "국민대",
    "숭실대학교": "숭실대", "세종대학교": "세종대", "아주대학교": "아주대",
    "단국대학교": "단국대", "명지대학교": "명지대", "광운대학교": "광운대",
    "이화여자대학교": "이화여대", "숙명여자대학교": "숙명여대",
    "동아대학교": "동아대", "동의대학교": "동의대", "동명대학교": "동명대",
    "영남대학교": "영남대", "계명대학교": "계명대", "조선대학교": "조선대",
    "한밭대학교": "한밭대", "창원대학교": "창원대", "군산대학교": "군산대",
    "목포대학교": "목포대", "순천대학교": "순천대", "금오공과대학교": "금오공대",
    "공주대학교": "공주대", "한림대학교": "한림대", "가천대학교": "가천대",
    "경기대학교": "경기대", "인천대학교": "인천대", "수원대학교": "수원대",
    "한국외국어대학교": "한국외대",
}
EN_UNIVERSITIES = {
    "seoul national university": "서울대",
    "pusan national university": "부산대", "busan national university": "부산대",
    "korea maritime and ocean university": "한국해양대", "korea maritime university": "한국해양대",
    "mokpo national maritime university": "목포해양대",
    "inha university": "인하대", "university of ulsan": "울산대",
    "korea advanced institute of science and technology": "KAIST", "kaist": "KAIST",
    "pohang university of science and technology": "포항공대", "postech": "포항공대",
    "ulsan national institute of science and technology": "UNIST",
    "gwangju institute of science and technology": "GIST",
    "daegu gyeongbuk institute of science and technology": "DGIST",
    "kyungpook national university": "경북대", "gyeongsang national university": "경상국립대",
    "chonnam national university": "전남대", "jeonbuk national university": "전북대",
    "chonbuk national university": "전북대", "chungnam national university": "충남대",
    "chungbuk national university": "충북대", "kangwon national university": "강원대",
    "jeju national university": "제주대", "pukyong national university": "부경대",
    "korea aerospace university": "한국항공대", "seoul national university of science and technology": "서울과기대",
    "university of seoul": "서울시립대", "yonsei university": "연세대",
    "korea university": "고려대", "hanyang university": "한양대",
    "sungkyunkwan university": "성균관대", "sogang university": "서강대",
    "chung-ang university": "중앙대", "chung ang university": "중앙대",
    "kyung hee university": "경희대", "konkuk university": "건국대",
    "dongguk university": "동국대", "hongik university": "홍익대",
    "kookmin university": "국민대", "soongsil university": "숭실대",
    "sejong university": "세종대", "ajou university": "아주대",
    "dankook university": "단국대", "myongji university": "명지대",
    "kwangwoon university": "광운대", "ewha womans university": "이화여대",
    "sookmyung women's university": "숙명여대", "dong-a university": "동아대",
    "yeungnam university": "영남대", "keimyung university": "계명대",
    "chosun university": "조선대", "changwon national university": "창원대",
    "kumoh national institute of technology": "금오공대", "gachon university": "가천대",
    "incheon national university": "인천대",
}

DOCTOR = re.compile(r"박사\s*학위\s*(?:청구\s*)?논문|박사\s*학위.{0,35}(?:제출|인준)|doctoral\s+(?:thesis|dissertation)|(?:ph\.?\s*d\.?|dphil)\s+(?:thesis|dissertation)|degree\s+of\s+doctor|doctor\s+of\s+philosophy", re.I | re.S)
MASTER = re.compile(r"석사\s*학위\s*(?:청구\s*)?논문|석사\s*학위.{0,35}(?:제출|인준)|master(?:['’]s|s)?\s+(?:thesis|dissertation)|degree\s+of\s+master|master\s+of\s+(?:science|engineering|arts)", re.I | re.S)
SUBMISSION = re.compile(r"학위\s*논문.{0,60}(?:제출|인준)|submitted.{0,130}(?:fulfil|requirements|degree)|in\s+partial\s+fulfil", re.I | re.S)
DOI = re.compile(r"\b10\.\d{4,9}/[\w.();:/-]+", re.I)
YEAR_RE = re.compile(r"(?<![\d./-])(?:18\d{2}|19\d{2}|20\d{2})(?![\d./-])")
MONTHS = r"January|February|March|April|May|June|July|August|September|October|November|December|Jan\.?|Feb\.?|Mar\.?|Apr\.?|Jun\.?|Jul\.?|Aug\.?|Sep\.?|Sept\.?|Oct\.?|Nov\.?|Dec\.?"
INVALID = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
RESERVED = re.compile(r"^(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(?:\.|$)", re.I)

@dataclass
class Paper:
    kind: str
    mark: str
    group: str = "normal"
    year: str = ""
    title: str = ""
    degree: str = ""
    university: str = ""
    reason: str = ""

@dataclass
class Row:
    path: Path
    paper: Paper = field(default_factory=lambda: Paper("분석 중", "…"))
    preview: str = ""
    checked: bool = False
    manual: bool = False
    result: str = ""

def clean(value):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(value or ""))).strip()

def normalized(value):
    return re.sub(r"[^\w]", "", clean(value).casefold())

def find_university(text):
    collapsed = re.sub(r"\s+", "", text)
    for full, short in sorted(UNIVERSITIES.items(), key=lambda item: -len(item[0])):
        if full in collapsed:
            return short
    # 줄바꿈과 무관하게 알려진 영문 대학명을 찾는다.
    low = clean(text).casefold()
    low = re.sub(r"\s*&\s*", " and ", low)
    for full, short in sorted(EN_UNIVERSITIES.items(), key=lambda item: -len(item[0])):
        if re.search(r"(?<!\w)" + re.escape(full) + r"(?!\w)", low):
            return short
    # 알 수 없는 대학은 명시된 한글 대학명만 일반 규칙으로 축약한다.
    m = re.search(r"(?:^|\s)([가-힣]{2,24})\s*대학교(?:\s*대학원)?", text)
    return m.group(1) + "대" if m else ""

def section(text, pat):
    return bool(re.search(r"(?im)^\s*(?:\d+(?:\.\d+)*[.)]?\s+)?(?:" + pat + r")(?:\s*[:.\-]|\s*$|\s+)", text))

def classify(front_pages, other_text, title_metadata=""):
    front = "\n".join(front_pages)
    primary = "\n".join(front_pages[:2])
    cover = "\n".join(front_pages[:4])
    full = front + "\n" + other_text
    cover_compact = re.sub(r"\s+", "", cover)
    # 명백한 표지 학위 표기를 우선한다. 본문/참고문헌의 학위 언급은 제외한다.
    thesis_marker = bool(re.search(r"박사학위(?:청구)?논문|석사학위(?:청구)?논문", cover_compact))
    cover_degree = bool(DOCTOR.search(cover) or MASTER.search(cover))
    clear_en = bool(re.search(r"(?:doctoral|ph\.?\s*d\.?|master(?:['’]s|s)?)\s+(?:thesis|dissertation)|(?:a|the)\s+(?:thesis|dissertation)\s+(?:submitted|presented)", primary, re.I))
    thesis = thesis_marker or (cover_degree and bool(SUBMISSION.search(cover))) or (clear_en and cover_degree and bool(re.search(r"university|institute|college|대학|연구원|과학기술원", cover, re.I)))
    if thesis:
        if re.search(r"박사학위(?:청구)?논문", cover_compact) or (DOCTOR.search(cover) and not re.search(r"석사학위(?:청구)?논문", cover_compact)):
            degree = "박사"
        elif MASTER.search(cover) or re.search(r"석사학위(?:청구)?논문", cover_compact):
            degree = "석사"
        else:
            degree = ""
        university = find_university(cover)
        korean = bool(university or re.search(r"(?:박사|석사)학위(?:청구)?논문", cover_compact))
        if not degree:
            return Paper("일반문서", "X", reason="학위 종류를 확인하지 못함")
        if korean:
            return Paper("국내 " + degree, "O", "korean", degree=degree,
                         university=university, reason="표지 학위 표기 확인")
        return Paper("해외 " + degree, "O", "foreign",
                     degree="PhD" if degree == "박사" else "Master", reason="학위 수여 문구 확인")

    score, hits = 0, []
    def award(cond, points, label):
        nonlocal score
        if cond:
            score += points
            hits.append(label)
    has_doi = bool(DOI.search(primary))
    has_abstract = section(front, r"abstract|초록|요약") or bool(re.search(r"\bA\s+B\s+S\s+T\s+R\s+A\s+C\s+T\b", primary, re.I))
    has_refs = section(full, r"references|bibliography|참고\s*문헌|인용\s*문헌")
    journal = bool(re.search(r"\bjournal\b|\bissn\b|\bvolume\s*\d+|\bvol\.\s*\d+|scientific data|science\s*direct|학회\s*논문집|학술지", primary, re.I))
    conference = bool(re.search(r"\bproceedings\b|(?:international|annual)\s+conference|conference\s+on\b|\bsymposium\b|학술\s*대회", primary, re.I))
    award(has_doi, 25, "DOI")
    award(journal or conference, 20, "출판/학회 정보")
    award(has_abstract, 18, "초록")
    award(has_refs, 17, "참고문헌")
    award(section(front, r"key\s*words|주요\s*어|핵심\s*어"), 10, "키워드")
    award(bool(re.search(r"\b(?:received|accepted|revised|published online)\b|접수일|채택일|게재확정", primary, re.I)), 10, "투고 정보")
    award(bool(re.search(r"\buniversity\b|\bdepartment\s+of\b|연구소|대학교|\b[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}\b", primary, re.I)), 8, "소속")
    for pattern in (r"introduction|서론", r"methods?|methodology|연구\s*방법|실험\s*방법", r"results?|discussion|결과|고찰", r"conclusions?|결론"):
        award(section(full, pattern), 5, "본문 구성")
    manual = bool(re.search(r"(?im)^\s*(?:user\s+manual|instruction\s+manual|installation\s+manual|product\s+catalo(?:g|gue)|lecture\s+\d+|course\s+materials|사용\s*설명서|강의\s*자료|수업\s*자료)\b", primary + "\n" + title_metadata))
    report = bool(re.search(r"(?im)^\s*(?:technical\s+report|annual\s+report|final\s+report|연구\s*보고서|최종\s*보고서)\b", primary + "\n" + title_metadata))
    award(manual, -60, "매뉴얼/강의자료")
    award(report, -35, "보고서")
    # 논문 형태를 갖추면서 일정 점수 이상이어야 한다.
    credible = (has_abstract and (has_refs or has_doi or journal or conference)) or (has_doi and (journal or conference) and has_refs)
    if score >= THRESHOLD and credible:
        return Paper("학술대회논문" if conference else "학술지 논문", "O",
                     reason=f"판별 점수 {score}: " + ", ".join(hits))
    return Paper("일반문서", "X", reason=f"판별 점수 {score}: " + ", ".join(hits))

def valid_year(s):
    return bool(s and s.isdigit() and 1800 <= int(s) <= date.today().year + 1)

def extract_year(front_pages, group):
    candidates = Counter()
    for i, page in enumerate(front_pages[:5]):
        # 참고문헌과 DOI 안의 숫자를 발행연도로 오인하지 않도록 한다.
        page = DOI.sub(" ", page)
        page = re.split(r"(?im)^\s*(?:references|bibliography|참고\s*문헌)\s*$", page)[0]
        for lineno, line in enumerate(page.splitlines()[:85]):
            line = clean(line)
            if not line:
                continue
            for year in YEAR_RE.findall(line):
                if not valid_year(year):
                    continue
                weight = max(1, 5-i)
                if re.search(rf"{year}\s*년\s*\d{{1,2}}\s*월|(?:{MONTHS})\s+(?:\d{{1,2}}[,]?\s+)?{year}|{year}\s*(?:년|년도)", line, re.I):
                    weight += 16 if group != "normal" else 8
                if re.search(r"published|publication date|available online|copyright|©|발행|게재|학위수여|제출|인준", line, re.I):
                    weight += 24
                if re.fullmatch(rf"\s*\(?{year}\)?\s*", line):
                    weight += 12
                if re.search(r"received|revised|접수|submitted|accepted", line, re.I):
                    weight -= 3
                if re.search(r"\bvol\.|\bvolume\b|©|\(\s*" + year + r"\s*\)", line, re.I):
                    weight += 8
                if group == "normal" and i == 0 and lineno < 16:
                    weight += 8
                if len(line) > 250:
                    weight -= 5
                candidates[year] += max(1, weight)
        # A first-page journal citation/footer usually contains the publication year.
    if candidates:
        return max(candidates, key=lambda y: (candidates[y], int(y)))
    return ""

TITLE_BAD = re.compile(
    r"^(?:abstract|key\s*words|introduction|references|contents|table of contents|acknowledg(?:e)?ments|copyright|doi\b|https?[:/]|www\.|journal\s+of\b|international\s+journal\b|scientific data\b|science\s*direct\b|article history|article info|research article|original article|full length article|open access|proceedings\b|volume\b|vol\.|issn\b|dissertation\b|doctoral\s+(?:thesis|dissertation)|ph\.?\s*d\.?\s+thesis|master(?:['’]s)?\s+thesis|a\s+(?:thesis|dissertation)\b|submitted\b|in partial\b|degree\s+of\b|doctor\s+of\b|master\s+of\b|department\s+of\b|faculty\s+of\b|graduate\s+school\b|university\s+of\b|by\b|박사\s*학위\s*(?:청구\s*)?논문|석사\s*학위\s*(?:청구\s*)?논문|지도\s*교수|초록|요약|목\s*차|참고\s*문헌|학술\s*대회|발행일|received\b|accepted\b|published\b|\d{4}\s*년)",
    re.I,
)
def plausible_title(s):
    s = clean(s)
    if not 12 <= len(s) <= 350 or TITLE_BAD.search(s):
        return False
    if re.search(r"\.pdf$|\.docx?$|microsoft word|untitled|^\d+$|^\d{4}\b|\bdoi:|\bhttps?://|@", s, re.I):
        return False
    if re.search(r"(?:대학교|대학원|과학기술원)\s*$|\buniversity\s*$|\binstitute\s*(?:of technology)?\s*$", s, re.I):
        return False
    return len(re.findall(r"[A-Za-z가-힣]", s)) >= 8

def title_line_width(value, size):
    """Approximate visual width for matching centred title lines.
    Koreans/CJK occupy one em; most Latin characters occupy roughly half an em.
    Used only as a layout hint, not as a measurement of rendered PDF glyphs.
    """
    width = 0.0
    for ch in value:
        if ch.isspace():
            width += 0.32
        elif unicodedata.east_asian_width(ch) in ("W", "F"):
            width += 1.0
        elif ch in "ilI.,:;!'|":
            width += 0.28
        elif ch in "MWmw":
            width += 0.85
        elif ch.isupper():
            width += 0.67
        else:
            width += 0.52
    return width * max(size, 1.0)


def likely_title_continuation(value):
    """Permit short second lines but exclude obvious cover/author/date fields."""
    if not value or TITLE_BAD.match(value):
        return False
    if re.search(r"(?:대학교|대학원|과학기술원|학과|전공)\s*$|\buniversity\s*$|\b(?:department|faculty|graduate school)\b|@|https?://|\bdoi:", value, re.I):
        return False
    if re.fullmatch(r"(?:\d{4}|\d{4}\s*년(?:\s*\d{1,2}\s*월)?|\d{1,2}\s*월|\d{4}[-/.]\d{1,2}(?:[-/.]\d{1,2})?)", value):
        return False
    if re.fullmatch(r"[가-힣]{2,4}", value):
        # Likely a Korean name; preserve short multi-word title phrases.
        return False
    return bool(re.search(r"[A-Za-z가-힣0-9]", value))


def join_title_blocks(page_blocks):
    """Join neighbouring fragments and left/centre-aligned title lines."""
    combined = []
    last_line = None
    for raw_value, size, x, y in page_blocks:
        value = clean(raw_value)
        if not value:
            continue
        if combined and last_line is not None:
            prev, ps, px, py = combined[-1]
            lv, ls, lx, ly = last_line
            em = max(size, ls, 1.0)
            similar_size = abs(size-ls) <= max(1.2, em * 0.10)
            dy = ly-y
            prev_width = title_line_width(lv, ls)
            next_width = title_line_width(value, size)
            left_aligned = abs(x-lx) <= max(12.0, em * 0.9)
            centre_aligned = abs((lx+prev_width/2)-(x+next_width/2)) <= max(em*2.0, max(prev_width,next_width)*0.12)
            same_line = abs(dy) <= max(2.0, em*0.25) and -em*0.8 <= x-(lx+prev_width) <= em*2.0
            next_line = em*0.38 <= dy <= em*2.6 and (left_aligned or centre_aligned)
            # A centred continuation on the next line can have a very different x
            # coordinate; alignment is checked by line centres, not start points.
            close = similar_size and (same_line or next_line)
            if (close and len(prev)+len(value)+1 <= 350
                    and likely_title_continuation(prev) and likely_title_continuation(value)):
                combined[-1] = (clean(prev+" "+value), max(size, ps), px, py)
                if same_line:
                    last_line = (clean(lv+" "+value), max(ls,size), lx, ly)
                else:
                    last_line = (value,size,x,y)
                continue
        combined.append((value,size,x,y))
        last_line = (value,size,x,y)
    return combined


def extract_title(front_pages, metadata_title, blocks, group):
    # Even a plausible PDF metadata title may contain only its first line.
    # Check the positional extraction first so a complete title can replace it.
    meta = clean(metadata_title)
    meta_key = normalized(meta)
    joined = normalized("\n".join(front_pages[:5]))
    valid_meta = plausible_title(meta) and len(meta_key) >= 12 and meta_key in joined
    candidates = []
    for pi, page_blocks in enumerate(blocks[:4 if group != "normal" else 2]):
        combined = join_title_blocks(page_blocks)
        for pos, (val, size, x, y) in enumerate(combined):
            if TITLE_BAD.match(val) or not plausible_title(val):
                continue
            words = len(val.split())
            if words < 3 and not re.search(r"[가-힣]", val):
                continue
            # Font size is only a hint: publisher headers, abstracts and author lists
            # are excluded as far as the extracted structure permits.
            score = min(size, 36)*2.0 + min(len(val), 120)*0.095 - pi*7 - pos*0.6
            if 10 <= len(val) <= 180:
                score += 7
            if re.search(r"\b(?:university|department|institute|school of|affiliation)\b|대학원|지도교수", val, re.I):
                score -= 20
            if re.search(r"[.;]$", val):
                score -= 8
            if val.count(",") >= 3:
                score -= 12
            candidates.append((score, val))
    if valid_meta:
        # Prefer a longer, geometrically joined candidate beginning with the
        # metadata title, rather than immediately returning a truncated title.
        extensions = [(score, val) for score,val in candidates
                      if score >= 24 and normalized(val).startswith(meta_key)
                      and len(normalized(val)) >= len(meta_key)+3]
        if extensions:
            return max(extensions, key=lambda pair: pair[0])[1]
        return meta
    if candidates:
        best = max(candidates, key=lambda pair: pair[0])
        if best[0] >= 24:
            return best[1]
    # Positional extraction can be missing in some PDFs.
    for page in front_pages[:3 if group != "normal" else 1]:
        for line in page.splitlines()[:25]:
            s = clean(line)
            if plausible_title(s) and (len(s.split()) >= 4 or re.search(r"[가-힣]", s)):
                return s
    return ""

def read_pdf(path):
    # Only a few representative pages are read; no uploaded data or network use.
    front, blocks, tail = [], [], []
    try:
        with path.open("rb") as stream:
            if b"%PDF-" not in stream.read(1024):
                raise ValueError("PDF 헤더 없음")
            stream.seek(0)
            reader = PdfReader(stream, strict=False)
            if reader.is_encrypted and not reader.decrypt(""):
                raise ValueError("암호 보호 PDF")
            count = len(reader.pages)
            if not count:
                raise ValueError("페이지 없음")
            try:
                meta = str((reader.metadata or {}).get("/Title", "") or "")
            except Exception:
                meta = ""
            headcount = min(5, count)
            for i in range(headcount):
                pieces = []
                def visitor(value, cm, tm, font, fontsize):
                    if value and value.strip():
                        a,b,c,d,e,f = map(float, cm)
                        ta,tb,tc,td,tx,ty = map(float, tm)
                        scale = ((ta*a+tb*c)**2+(ta*b+tb*d)**2)**0.5
                        size = abs(float(fontsize)) * max(0.1, scale)
                        x,y = tx*a+ty*c+e, tx*b+ty*d+f
                        pieces.append((value, size, x, y))
                try:
                    t = reader.pages[i].extract_text(visitor_text=visitor) or ""
                except Exception:
                    try:
                        t = reader.pages[i].extract_text() or ""
                    except Exception:
                        t = ""
                front.append(t)
                blocks.append(pieces)
            positions = sorted({count//3, count//2, *range(max(0,count-5), count)} - set(range(headcount)))
            for i in positions:
                try:
                    tail.append(reader.pages[i].extract_text() or "")
                except Exception:
                    pass
            if sum(ch.isalnum() for ch in "\n".join(front+tail)) < 20:
                raise ValueError("텍스트 추출 불가 (스캔 PDF 등)")
            paper = classify(front, "\n".join(tail), meta)
            if paper.mark == "O":
                paper.year = extract_year(front, paper.group)
                paper.title = extract_title(front, meta, blocks, paper.group)
                if not paper.title or not paper.year or (paper.group == "korean" and not paper.university):
                    paper.reason += " / 파일명 정보 일부 미추출"
            return paper
    except Exception as exc:
        return Paper("인식 불가", "-", reason=str(exc))

def filename_units(s):
    return len(s.encode("utf-16-le")) // 2

def ensure_extension(name, suffix=".pdf"):
    name = name.strip()
    if name.casefold().endswith(".pdf"):
        name = name[:-4]
    return name + suffix

def sanitize_auto(name, suffix):
    s = clean(name)
    if s.casefold().endswith(".pdf"):
        s = s[:-4]
    s = s.replace(":", " - ").replace("/", "-").replace("\\", "-")
    s = clean(INVALID.sub("", s)).rstrip(" .")
    if RESERVED.match(s):
        s = "_" + s
    while filename_units(s+suffix) > 240 and s:
        s = s[:-1]
    return s.rstrip(" .") + suffix if s else ""

def validate_pattern(pattern, group):
    if not pattern.strip():
        raise ValueError("파일명 양식을 입력하세요.")
    allowed = {"year", "title"} | ({"degree"} if group != "normal" else set()) | ({"university"} if group == "korean" else set())
    try:
        for literal, name, spec, conversion in string.Formatter().parse(pattern):
            if name is not None and (name not in allowed or spec or conversion):
                raise ValueError("지원하지 않는 변수: {" + name + "}")
    except ValueError:
        raise
    return True

def make_preview(paper, patterns, suffix=".pdf"):
    if paper.mark != "O":
        return ""
    pattern = patterns[paper.group]
    validate_pattern(pattern, paper.group)
    values = {k: getattr(paper, k, "") for k in VARIABLES}
    if any(not values[name] for _, name, _, _ in string.Formatter().parse(pattern) if name is not None):
        return ""
    return sanitize_auto(pattern.format(**values), suffix)

def validate_filename(name):
    if not name or name == "-" or not name.lower().endswith(".pdf") or not name[:-4].strip():
        return "PDF 파일명을 입력하세요."
    if INVALID.search(name) or name.endswith((" ", ".")) or name[:-4].endswith((" ", ".")):
        return "파일명에 사용할 수 없는 문자 또는 끝 공백/마침표"
    if RESERVED.match(name):
        return "Windows 예약 파일명"
    if filename_units(name) > 255:
        return "파일명이 너무 깁니다."
    return ""

def pdf_files(folder):
    return sorted((p for p in folder.iterdir() if p.is_file() and not p.is_symlink() and p.suffix.casefold()==".pdf"), key=lambda p:p.name.casefold())

def safe_rename(source, target):
    """Never overwrite a different file; keep changes in the same directory."""
    if source.name == target.name:
        return
    if target.exists() or target.is_symlink():
        # Windows allows case-only renames; other existing names are never replaced.
        if os.name == "nt" and source.name.casefold() == target.name.casefold() and os.path.samefile(source, target):
            os.rename(source, target)
            return
        raise FileExistsError(str(target))
    if os.name == "nt":
        # os.rename raises FileExistsError rather than overwriting on Windows.
        os.rename(source, target)
    else:
        # POSIX os.rename overwrites, so use an exclusive hard link then unlink.
        os.link(source, target)
        try:
            source.unlink()
        except Exception:
            target.unlink()
            raise


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1240x720")
        self.minsize(900, 560)
        self.configure(bg="#f2f4f7")
        self.rows: dict[str, Row] = {}
        self.folder: Path | None = None
        self.generation = 0
        self.cancel_event = threading.Event()
        self.events = queue.Queue()
        self.busy = False
        self.editor = None
        self.edit_iid = None
        self._resize_job = None

        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        font = ("맑은 고딕" if os.name == "nt" else "TkDefaultFont", 10)
        self.option_add("*Font", font)
        style.configure("TFrame", background="#f2f4f7")
        style.configure("Panel.TFrame", background="#ffffff")
        style.configure("TLabel", background="#f2f4f7", foreground="#243245", font=font)
        style.configure("Panel.TLabel", background="#ffffff", foreground="#243245", font=font)
        style.configure("Hint.TLabel", background="#f2f4f7", foreground="#5d6c7b")
        style.configure("PanelHint.TLabel", background="#ffffff", foreground="#5d6c7b")
        style.configure("Title.TLabel", font=(font[0], 17, "bold"), foreground="#172536")
        style.configure("Heading.TLabel", font=(font[0], 11, "bold"), background="#ffffff")
        style.configure("TButton", padding=(12, 7))
        style.configure("Accent.TButton", background="#245da8", foreground="white", font=(font[0], 10, "bold"), padding=(18, 10))
        style.map("Accent.TButton", background=[("active", "#194983"), ("disabled", "#91a6bf")], foreground=[("disabled", "#f0f3f8")])
        style.configure("Treeview", rowheight=31, fieldbackground="#ffffff", background="#ffffff",
                        foreground="#243245", borderwidth=0, font=font)
        style.configure("Treeview.Heading", font=(font[0], 10, "bold"), background="#e8edf4",
                        foreground="#243245", padding=(4, 9))
        style.map("Treeview", background=[("selected", "#d9e7fa")], foreground=[("selected", "#172536")])
        style.configure("Horizontal.TProgressbar", background="#245da8", troughcolor="#e0e7ef")

        main = ttk.Frame(self, padding=18)
        main.pack(fill="both", expand=True)
        main.columnconfigure(0, weight=1)
        main.rowconfigure(4, weight=1)
        ttk.Label(main, text=APP_TITLE, style="Title.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 12))

        toolbar = ttk.Frame(main)
        toolbar.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        ttk.Button(toolbar, text="폴더 불러오기", command=self.choose_folder).pack(side="left", padx=(0,8))
        ttk.Button(toolbar, text="목록 초기화", command=self.reset).pack(side="left")
        self.path_label = ttk.Label(toolbar, text="선택 폴더: 없음", style="Hint.TLabel", anchor="w")
        self.path_label.pack(side="left", padx=18, fill="x", expand=True)
        self.path_label.bind("<Button-1>", lambda e: self.show_path())
        formats = ttk.Frame(main, style="Panel.TFrame", padding=(15,12))
        formats.grid(row=2, column=0, sticky="ew", pady=(0,12))
        formats.columnconfigure(1, weight=1)
        ttk.Label(formats, text="파일명 양식", style="Heading.TLabel").grid(row=0, column=0, columnspan=2, sticky="w", pady=(0,9))
        self.patterns = {}
        self.pattern_entries = {}
        for index, (group, label) in enumerate((("normal","일반 논문"),("korean","국내 학위논문"),("foreign","해외 학위논문")), 1):
            ttk.Label(formats, text=label, style="Panel.TLabel", width=17).grid(row=index, column=0, sticky="w", pady=3)
            var = tk.StringVar(value=FORMATS[group])
            entry = ttk.Entry(formats, textvariable=var)
            entry.grid(row=index, column=1, sticky="ew", pady=3)
            self.patterns[group] = var
            self.pattern_entries[group] = entry
            var.trace_add("write", self.on_pattern)
        ttk.Label(formats, text="사용 가능 변수: {year}, {title}, {degree}(학위논문), {university}(국내 학위논문)",
                  style="PanelHint.TLabel").grid(row=4, column=0, columnspan=2, sticky="w", pady=(7,0))

        statusbar = ttk.Frame(main)
        statusbar.grid(row=3,column=0,sticky="ew",pady=(0,7))
        ttk.Label(statusbar,text="파일 상태",font=(font[0],11,"bold")).pack(side="left")
        ttk.Label(statusbar,text="변경 예정 파일명 더블클릭: 직접 수정  |  현재 파일명 더블클릭: PDF 열기",
                  style="Hint.TLabel").pack(side="right")

        table_frame = ttk.Frame(main, style="Panel.TFrame")
        table_frame.grid(row=4,column=0,sticky="nsew")
        table_frame.rowconfigure(0,weight=1)
        table_frame.columnconfigure(0,weight=1)
        columns = ("check","number","original","mark","kind","preview")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings", selectmode="browse")
        specs = (
            ("check","☐",47,47,"center",False), ("number","No",52,42,"center",False),
            ("original","현재 파일명",260,180,"w",True), ("mark","논문 여부",85,75,"center",False),
            ("kind","논문 유형",125,100,"center",False), ("preview","변경 예정 파일명",580,300,"w",True)
        )
        for col, name, width, minwidth, anchor, stretch in specs:
            self.tree.heading(col, text=name, anchor="center" if col != "preview" else "w")
            self.tree.column(col, width=width, minwidth=minwidth, anchor=anchor, stretch=stretch)
        self.tree.heading("check", command=self.toggle_all)
        self.tree.tag_configure("paper", foreground="#12613e")
        self.tree.tag_configure("ordinary", foreground="#53606d")
        self.tree.tag_configure("unreadable", foreground="#a84a37")
        self.tree.tag_configure("manual", foreground="#245da8")
        self.tree.tag_configure("unread", foreground="#778697")
        self.tree.grid(row=0,column=0,sticky="nsew")
        vbar=ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        hbar=ttk.Scrollbar(table_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vbar.set,xscrollcommand=hbar.set)
        vbar.grid(row=0,column=1,sticky="ns")
        hbar.grid(row=1,column=0,sticky="ew")
        self.tree.bind("<Button-1>",self.click)
        self.tree.bind("<Double-1>",self.double_click)
        self.tree.bind("<Button-3>",self.context_menu)
        self.tree.bind("<space>",self.keyboard_toggle)
        self.tree.bind("<F2>",lambda e:self.start_edit(self.tree.focus()))
        self.tree.bind("<Configure>", lambda e: self.finish_edit(True) if self.editor else None)

        footer=ttk.Frame(main)
        footer.grid(row=5,column=0,sticky="ew",pady=(10,0))
        footer.columnconfigure(0,weight=1)
        self.summary_var=tk.StringVar(value="")
        ttk.Label(footer,textvariable=self.summary_var).grid(row=0,column=0,columnspan=2,sticky="w",pady=(0,6))
        self._progress=tk.DoubleVar(value=0)
        self.progress_text=tk.StringVar(value="분석 대기")
        ttk.Progressbar(footer,variable=self._progress,maximum=100).grid(row=1,column=0,sticky="ew",padx=(0,10))
        ttk.Label(footer,textvariable=self.progress_text,style="Hint.TLabel").grid(row=1,column=1,sticky="w")
        self.rename_button=ttk.Button(footer,text="선택 파일 이름 변경",command=self.rename,style="Accent.TButton")
        self.rename_button.grid(row=0,column=2,rowspan=2,sticky="e",padx=(20,0))
        self.count_update()
        self.protocol("WM_DELETE_WINDOW",self.close)
        self.after(80,self.poll)

    def show_path(self):
        if self.folder:
            messagebox.showinfo("선택 폴더", str(self.folder), parent=self)

    def values(self):
        return {k:v.get() for k,v in self.patterns.items()}

    def pattern_errors(self):
        errors=[]
        for k, v in self.values().items():
            try:
                validate_pattern(v,k)
                self.pattern_entries[k].state(["!invalid"])
            except ValueError as exc:
                errors.append(str(exc))
                self.pattern_entries[k].state(["invalid"])
        return errors

    def on_pattern(self, *_):
        if not hasattr(self, "tree"):
            return
        if self.pattern_errors():
            self.count_update()
            return
        for iid,row in self.rows.items():
            if not row.manual:
                self.regenerate(row)
                self.draw_row(iid)
        self.count_update()

    def regenerate(self,row):
        try:
            row.preview=make_preview(row.paper,self.values(),row.path.suffix)
        except ValueError:
            row.preview=""
        if not row.preview:
            row.checked=False

    def reset(self):
        self.finish_edit(False)
        self.cancel_event.set()
        self.generation+=1
        self.busy=False
        self.rows.clear()
        self.tree.delete(*self.tree.get_children())
        self.folder=None
        self.path_label.configure(text="선택 폴더: 없음")
        self._progress.set(0)
        self.progress_text.set("분석 대기")
        self.count_update()

    def choose_folder(self):
        folder=filedialog.askdirectory(parent=self,title="PDF가 들어 있는 폴더 선택",
                                       initialdir=str(self.folder or Path.home()))
        if not folder:
            return
        try:
            paths=pdf_files(Path(folder))
        except OSError as exc:
            messagebox.showerror("폴더 열기 오류",str(exc),parent=self)
            return
        self.reset()
        self.folder=Path(folder)
        self.path_label.configure(text="선택 폴더: "+folder)
        self.progress_text.set("분석 대기" if paths else "PDF 없음")
        if not paths:
            return
        self.busy=True
        self.cancel_event=threading.Event()
        for n,path in enumerate(paths,1):
            iid=str(n)
            self.rows[iid]=Row(path)
            self.tree.insert("","end",iid=iid)
            self.draw_row(iid)
        self.count_update()
        gen, cancel, events=self.generation,self.cancel_event,self.events
        def worker():
            for n,path in enumerate(paths,1):
                if cancel.is_set():
                    break
                events.put((gen,str(n),read_pdf(path)))
            events.put((gen,None,None))
        threading.Thread(target=worker,daemon=True).start()

    def poll(self):
        try:
            for _ in range(20):
                gen,iid,paper=self.events.get_nowait()
                if gen!=self.generation:
                    continue
                if iid is None:
                    self.busy=False
                    self._progress.set(100)
                    self.progress_text.set("분석 완료 100%")
                else:
                    row=self.rows.get(iid)
                    if row is None:
                        continue
                    row.paper=paper
                    if not row.manual:
                        self.regenerate(row)
                        row.checked=paper.mark=="O" and bool(row.preview) and row.preview!=row.path.name
                    self.draw_row(iid)
                    done=sum(r.paper.mark!="…" for r in self.rows.values())
                    progress=100*done/max(1,len(self.rows))
                    self._progress.set(progress)
                    self.progress_text.set(f"분석 중  {done}/{len(self.rows)} ({progress:.0f}%)")
                self.count_update()
        except queue.Empty:
            pass
        self.after(80,self.poll)

    def draw_row(self,iid):
        row=self.rows[iid]
        mark=row.paper.mark
        tag="manual" if row.manual else {"O":"paper","X":"ordinary","-":"unreadable","…":"unread"}.get(mark,"ordinary")
        kind=row.paper.kind
        self.tree.item(iid,values=("☑" if row.checked else "☐",iid,row.path.name,
                                   mark,kind,row.preview or "-"),tags=(tag,))

    def count_update(self):
        marks=Counter(r.paper.mark for r in self.rows.values())
        checked=sum(r.checked for r in self.rows.values())
        missing=sum(r.paper.mark=="O" and not r.preview for r in self.rows.values())
        text=f"전체: {len(self.rows)}개   논문: {marks['O']}개   일반문서: {marks['X']}개   인식 불가: {marks['-']}개   선택: {checked}개"
        if marks["…"]:
            text+=f"   분석 중: {marks['…']}개"
        if missing:
            text+=f"   파일명 직접 입력 필요: {missing}개"
        self.summary_var.set(text)
        selectable=[r for r in self.rows.values() if r.paper.mark!="…" and r.preview and r.preview!=r.path.name]
        self.tree.heading("check",text="☑" if selectable and all(r.checked for r in selectable) else "☐")
        self.rename_button.configure(state="normal" if checked and not self.busy and not self.pattern_errors() else "disabled")

    def click(self,e):
        if self.tree.identify_region(e.x,e.y)=="cell" and self.tree.identify_column(e.x)=="#1":
            iid=self.tree.identify_row(e.y)
            if iid:
                self.toggle(iid)
                return "break"

    def keyboard_toggle(self,e):
        iid=self.tree.focus()
        if iid:
            self.toggle(iid)
        return "break"

    def toggle(self,iid):
        row=self.rows.get(iid)
        if not row or row.paper.mark=="…":
            return
        row.checked=not row.checked
        self.draw_row(iid)
        self.count_update()

    def toggle_all(self):
        eligible={iid for iid,r in self.rows.items() if r.paper.mark!="…" and r.preview and r.preview!=r.path.name}
        select=not (eligible and all(self.rows[iid].checked for iid in eligible))
        for iid,r in self.rows.items():
            r.checked=select and iid in eligible
            self.draw_row(iid)
        self.count_update()

    def double_click(self,e):
        if self.tree.identify_region(e.x,e.y)!="cell":
            return
        iid=self.tree.identify_row(e.y)
        col=self.tree.identify_column(e.x)
        if not iid:
            return
        if col=="#6":
            self.start_edit(iid)
        elif col=="#3":
            try:
                if os.name=="nt":
                    os.startfile(str(self.rows[iid].path))
                else:
                    import subprocess
                    subprocess.Popen(["xdg-open",str(self.rows[iid].path)])
            except OSError as exc:
                messagebox.showerror("파일 열기 오류",str(exc),parent=self)

    def context_menu(self,e):
        iid=self.tree.identify_row(e.y)
        if not iid:
            return
        row=self.rows[iid]
        menu=tk.Menu(self,tearoff=False)
        menu.add_command(label="파일명 직접 수정", command=lambda:self.start_edit(iid))
        menu.add_command(label="자동 생성 파일명 복원",command=lambda:self.restore(iid))
        menu.add_separator()
        menu.add_command(label="판별 근거 보기",command=lambda:messagebox.showinfo("판별 근거",row.paper.reason or "분석 대기",parent=self))
        menu.tk_popup(e.x_root,e.y_root)

    def restore(self,iid):
        row=self.rows[iid]
        row.manual=False
        self.regenerate(row)
        row.checked=row.paper.mark=="O" and bool(row.preview) and row.preview!=row.path.name
        self.draw_row(iid)
        self.count_update()

    def start_edit(self,iid):
        row=self.rows.get(iid)
        if not row or row.paper.mark=="…":
            return
        self.finish_edit(True)
        self.tree.see(iid)
        self.update_idletasks()
        box=self.tree.bbox(iid,"preview")
        if not box:
            return
        x,y,w,h=box
        self.edit_iid=iid
        self.editor=ttk.Entry(self.tree)
        self.editor.insert(0,row.preview or row.path.name)
        self.editor.place(x=x,y=y,width=w,height=h)
        self.editor.select_range(0,"end")
        self.editor.focus_set()
        self.editor.bind("<Return>",lambda e:self.finish_edit(True))
        self.editor.bind("<Escape>",lambda e:self.finish_edit(False))
        self.editor.bind("<FocusOut>",lambda e:self.finish_edit(True))

    def finish_edit(self,save):
        if not self.editor:
            return
        editor,iid=self.editor,self.edit_iid
        self.editor,self.edit_iid=None,None
        val=editor.get().strip()
        editor.destroy()
        if save and iid in self.rows:
            row=self.rows[iid]
            row.preview=ensure_extension(val,row.path.suffix) if val and val!="-" else ""
            row.manual=True
            row.checked=bool(row.preview and row.preview!=row.path.name)
            self.draw_row(iid)
            self.count_update()
        self.tree.focus_set()

    def rename(self):
        self.finish_edit(True)
        if self.busy:
            return
        if self.pattern_errors():
            messagebox.showerror("양식 오류","파일명 양식을 확인하세요.",parent=self)
            return
        selected=[(iid,r) for iid,r in self.rows.items() if r.checked]
        plans,errors,destinations=[],[],set()
        try:
            existing={p.name.casefold():p for p in self.folder.iterdir()} if self.folder else {}
        except OSError as exc:
            messagebox.showerror("폴더 오류",str(exc),parent=self)
            return
        for iid,row in selected:
            if row.preview==row.path.name:
                continue
            err=validate_filename(row.preview)
            if not row.path.is_file() or row.path.is_symlink():
                err="원본 파일을 찾을 수 없거나 일반 파일이 아님"
            target=row.path.with_name(row.preview) if not err else None
            if target is not None:
                key=target.name.casefold()
                if key in destinations:
                    err="선택한 파일끼리 동일한 이름"
                elif key in existing:
                    existing_path=existing[key]
                    if existing_path.name!=row.path.name:
                        err="동일한 이름의 파일이 이미 존재함"
                destinations.add(key)
            if err:
                errors.append(f"{row.path.name}: {err}")
            else:
                plans.append((iid,row,target))
        if errors:
            messagebox.showerror("파일명 변경 불가","아래 오류를 수정한 후 다시 시도하세요.\n\n"+"\n".join(errors[:15])+ (f"\n외 {len(errors)-15}건" if len(errors)>15 else ""),parent=self)
            return
        if not plans:
            messagebox.showinfo("변경할 파일 없음","현재 파일명과 변경 예정 파일명이 같습니다.",parent=self)
            return
        if not messagebox.askyesno("파일 이름 변경",f"선택한 {len(plans)}개 파일의 이름을 변경하시겠습니까?\n\n기존 파일의 내용은 변경하지 않습니다.",parent=self):
            return
        failed=[]
        count=0
        for iid,row,target in plans:
            try:
                safe_rename(row.path,target)
                row.path=target
                row.checked=False
                self.draw_row(iid)
                count+=1
            except OSError as exc:
                failed.append(f"{row.path.name}: {exc}")
        self.count_update()
        if failed:
            messagebox.showwarning("일부 이름 변경 실패",f"변경 완료: {count}개 / 실패: {len(failed)}개\n\n"+"\n".join(failed[:12]),parent=self)
        else:
            messagebox.showinfo("변경 완료",f"{count}개 파일의 이름을 변경했습니다.",parent=self)

    def close(self):
        self.cancel_event.set()
        self.destroy()

if __name__=="__main__":
    App().mainloop()
