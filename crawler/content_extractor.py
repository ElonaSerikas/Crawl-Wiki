"""DOM-level content extraction — Readability-style + line information scoring."""
import re
from bs4 import BeautifulSoup, Tag

_CONTENT_KEYWORDS = ["content", "article", "main", "body", "mw-content-text",
                      "mw-parser-output", "lemma-content", "lemma-summary",
                      "topic-content", "subject", "entry-content", "post",
                      "wiki-content", "page-content", "mw-body",
                      "moe-article", "moe-body", "poem"]
_NOISE_KEYWORDS = ["sidebar", "nav", "footer", "comment", "menu", "widget",
                    "advert", "toc", "footnote", "references", "toolbar",
                    "breadcrumb", "paginator", "related"]
_DISPLAY_NONE_RE = re.compile(r'display\s*:\s*none', re.I)
_HIDDEN_CLASS_RE = re.compile(r'hidden?\s|hide', re.I)


def extract_content(html: str) -> str:
    if not html:
        return ""
    soup = BeautifulSoup(html, "lxml")
    for tag in soup.find_all(['script', 'style', 'nav', 'footer', 'aside',
                              'noscript', 'iframe', 'form', 'button', 'select']):
        tag.decompose()
    for tag in soup.find_all(style=_DISPLAY_NONE_RE):
        tag.decompose()
    for tag in soup.find_all(class_=_HIDDEN_CLASS_RE):
        if tag.get_text(strip=True):
            tag.decompose()

    candidates = _find_candidates(soup)
    if not candidates:
        # Fallback: get all text from body
        return soup.get_text(separator="\n", strip=True)
    best = max(candidates, key=lambda n: _score_node(n))
    return best.get_text(separator="\n", strip=True)


def _find_candidates(soup: BeautifulSoup) -> list[Tag]:
    candidates = []
    for tag in soup.find_all(['article', 'main', 'div', 'section']):
        text = tag.get_text(strip=True)
        if len(text) < 80:
            continue
        # Only reject nodes that are OVERWHELMINGLY links
        link_text = sum(len(a.get_text(strip=True)) for a in tag.find_all('a'))
        text_len = max(len(text), 1)
        if link_text > 0 and link_text / text_len > 0.85:
            continue
        # Skip nodes with obvious noise classes
        cls_lower = ' '.join(tag.get('class', [])).lower()
        if any(k in cls_lower for k in ['nav', 'sidebar']):
            continue
        candidates.append(tag)
    return candidates


def _score_node(node: Tag) -> float:
    text = node.get_text(strip=True)
    if not text:
        return -1.0
    markup = str(node)
    text_len = max(len(text), 1)
    total_len = max(len(markup), 1)
    link_text = sum(len(a.get_text(strip=True)) for a in node.find_all('a'))
    text_density = len(text) / total_len
    link_density = link_text / text_len
    cls = ' '.join(node.get('class', [])).lower()
    nid = (node.get('id', '') or '').lower()
    class_score = 0.0
    for kw in _CONTENT_KEYWORDS:
        if kw in cls or kw in nid:
            class_score = max(class_score, 0.3)
    for kw in _NOISE_KEYWORDS:
        if kw in cls or kw in nid:
            class_score = min(class_score, -0.4)
    tag_bonus = 0.1 if node.name in ('article', 'main') else 0.0
    return text_density * 0.35 + (1 - link_density) * 0.35 + class_score + tag_bonus


def line_information_score(line: str) -> float:
    if not line or len(line) < 4:
        return 0.0
    total = len(line)
    alpha = sum(1 for c in line if c.isalpha())
    digit = sum(1 for c in line if c.isdigit())
    punct = sum(1 for c in line if c in '，。、？！；：""''（）【】《》.,!?;:()[]{}""''')
    space = sum(1 for c in line if c.isspace())
    non_alpha = total - alpha - space
    diversity = min(non_alpha / max(total, 1) * 2, 1.0)
    punct_ratio = punct / max(total, 1)
    punct_score = min(punct_ratio * 3, 0.4)
    if len(line) < 4:
        len_score = 0.0
    elif len(line) < 10:
        len_score = 0.3
    elif len(line) < 300:
        len_score = 0.8
    else:
        len_score = 0.4
    digit_ratio = digit / max(total, 1)
    digit_penalty = max(0, digit_ratio - 0.3) * 2
    has_spaces = space > 0
    ascii_penalty = 0.0
    if sum(1 for c in line if c.isascii()) / max(total, 1) > 0.9 and not has_spaces and len(line) > 20:
        ascii_penalty = 0.3
    score = diversity * 0.2 + punct_score * 0.1 + len_score * 0.5 - digit_penalty - ascii_penalty
    return max(score, 0.0)
