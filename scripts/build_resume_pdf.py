#!/usr/bin/env python3
"""Build the public résumé PDF from site/resume.html.

Run with Python 3 and ReportLab installed:
    python3 -m pip install reportlab
    python3 scripts/build_resume_pdf.py
The website and GitHub Pages workflow do not require ReportLab.
"""
from dataclasses import dataclass, field
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse
import re

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, HRFlowable

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "site" / "resume.html"
OUTPUT = ROOT / "site" / "Deepak_Tiwari_Resume.pdf"


@dataclass
class Node:
    tag: str
    attrs: dict = field(default_factory=dict)
    children: list = field(default_factory=list)

    def text(self):
        return "".join(c.text() if isinstance(c, Node) else c for c in self.children).strip()


class ResumeParser(HTMLParser):
    """Parse only the public main résumé content, not navigation or scripts."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("main")
        self.stack = []
        self.active = False

    def handle_starttag(self, tag, attrs):
        if tag == "main":
            self.active = True
            self.stack = [self.root]
        elif self.active:
            if tag in {"br", "hr", "img", "input"}:
                return
            child = Node(tag, dict(attrs))
            self.stack[-1].children.append(child)
            self.stack.append(child)

    def handle_endtag(self, tag):
        if tag == "main" and self.active:
            self.active = False
            self.stack = []
        elif self.active and self.stack[-1].tag == tag:
            self.stack.pop()

    def handle_data(self, data):
        if self.active:
            self.stack[-1].children.append(data)


def normalized(value):
    return re.sub(r"\s+", " ", value.replace("—", "-").replace("–", "-")).strip()


def inline(node):
    if isinstance(node, str):
        return escape(node.replace("—", "-").replace("–", "-"))
    body = "".join(inline(child) for child in node.children)
    if node.tag in {"strong", "b"}:
        return f"<b>{body}</b>"
    if node.tag == "a":
        href = node.attrs.get("href", "")
        url = urlparse(href)
        if url.scheme in {"https", "mailto"}:
            return f'<link href="{escape(href, quote=True)}" color="#234f3a">{body}</link>'
    return body


def first(node, tag):
    return next((c for c in node.children if isinstance(c, Node) and c.tag == tag), None)


def main():
    parser = ResumeParser()
    parser.feed(INPUT.read_text(encoding="utf-8"))
    parser.close()
    if not parser.root.children:
        raise ValueError("No résumé main content found")

    ink = colors.HexColor("#162027")
    muted = colors.HexColor("#4b5957")
    green = colors.HexColor("#315d43")
    style = {
        "name": ParagraphStyle("Name", fontName="Helvetica-Bold", fontSize=25, leading=29, textColor=ink, spaceAfter=3),
        "role": ParagraphStyle("Role", fontName="Helvetica-Bold", fontSize=10.5, leading=12.5, textColor=green, spaceAfter=5),
        "contact": ParagraphStyle("Contact", fontName="Helvetica", fontSize=9.4, leading=12, textColor=muted, spaceAfter=5),
        "section": ParagraphStyle("Section", fontName="Helvetica-Bold", fontSize=11.0, leading=13.5, textColor=green, spaceBefore=9, spaceAfter=2, keepWithNext=True),
        "sub": ParagraphStyle("Subheading", fontName="Helvetica-Bold", fontSize=10.5, leading=12.8, textColor=ink, spaceBefore=4, spaceAfter=2, keepWithNext=True),
        "body": ParagraphStyle("Body", fontName="Helvetica", fontSize=10.1, leading=12.75, textColor=ink, spaceAfter=3, alignment=TA_LEFT),
        "bullet": ParagraphStyle("Bullet", fontName="Helvetica", fontSize=10.1, leading=12.75, textColor=ink, leftIndent=10, bulletIndent=0, spaceAfter=2),
        "skill": ParagraphStyle("Skill", fontName="Helvetica", fontSize=9.9, leading=12.3, textColor=ink, spaceAfter=1.5),
    }

    story = []
    def add(markup, kind, **kwargs):
        story.append(Paragraph(markup, style[kind], **kwargs))

    for node in parser.root.children:
        if not isinstance(node, Node):
            continue
        if node.tag == "header":
            heading, role = first(node, "h1"), first(node, "p")
            contact = first(node, "div")
            add(escape(normalized(heading.text())), "name")
            add(inline(role), "role")
            contacts = [inline(c) for c in contact.children if isinstance(c, Node)]
            # Two explicit lines keep full contact URLs within the A4 text column.
            add(" &nbsp;|&nbsp; ".join(contacts[:3]), "contact")
            add(" &nbsp;|&nbsp; ".join(contacts[3:]), "contact")
        elif node.tag == "h2":
            add(escape(normalized(node.text()).upper()), "section")
            rule = HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#b8c9bc"), spaceBefore=0, spaceAfter=4)
            rule.keepWithNext = True
            story.append(rule)
        elif node.tag == "div" and "resume-sub" in node.attrs.get("class", "").split():
            h, sub = first(node, "h3"), first(node, "small")
            markup = inline(h)
            if sub:
                markup += " &nbsp; <font name='Helvetica' color='#596966'>| " + inline(sub) + "</font>"
            add(markup, "sub")
        elif node.tag == "h3":
            add(inline(node), "sub")
        elif node.tag == "p":
            add(inline(node), "body")
        elif node.tag == "ul":
            for item in node.children:
                if isinstance(item, Node) and item.tag == "li":
                    add(inline(item), "bullet", bulletText="•")
        elif node.tag == "div" and "resume-skills" in node.attrs.get("class", "").split():
            for item in node.children:
                if isinstance(item, Node) and item.tag == "p":
                    add(inline(item), "skill")
        else:
            raise ValueError(f"Unhandled résumé element: {node.tag} {node.attrs}")

    doc = SimpleDocTemplate(
        str(OUTPUT), pagesize=A4,
        rightMargin=37, leftMargin=37, topMargin=29, bottomMargin=29,
        title="Deepak Tiwari | Software Engineering Resume",
        author="Deepak Tiwari",
        subject="Open-source software engineering, backend development and supply-chain data",
    )
    doc.build(story)
    print(f"Built {OUTPUT.name} from {INPUT.name}")


if __name__ == "__main__":
    main()
