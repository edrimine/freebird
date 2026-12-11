import re
from html.parser import HTMLParser
from urllib.parse import urlsplit
from .common import OutlookError, fingerprint


class ReadableHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hidden += 1
        if self.hidden:
            return
        if tag in ("p", "div", "br", "tr", "h1", "h2", "h3", "blockquote"):
            self.parts.append("\n")
        if tag == "li":
            self.parts.append("\n- ")
        if tag in ("td", "th"):
            self.parts.append(" | ")
        if tag == "a":
            href = dict(attrs).get("href", "")
            self.links.append(href if urlsplit(href).scheme in ("https", "http", "mailto") else "")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.hidden = max(0, self.hidden - 1)
            return
        if self.hidden:
            return
        if tag == "a" and self.links:
            href = self.links.pop()
            if href:
                self.parts.append(" (" + href + ")")
        if tag in ("p", "div", "tr", "li", "blockquote"):
            self.parts.append("\n")

    def handle_data(self, text):
        if not self.hidden:
            self.parts.append(text)


def normalize(raw):
    required = ("id", "subject", "body", "receivedDateTime", "lastModifiedDateTime")
    if not isinstance(raw, dict) or any(k not in raw for k in required):
        raise OutlookError("graph_format", "Incomplete message; checkpoint was not advanced.")
    if not isinstance(raw["id"], str) or not raw["id"] or not isinstance(raw["body"], dict):
        raise OutlookError("graph_format", "Invalid message identifier or body.")
    body = raw["body"].get("content", "")
    if not isinstance(body, str):
        raise OutlookError("graph_format", "Message body must be text.")
    if raw["body"].get("contentType", "text").lower() == "html":
        parser = ReadableHTML()
        parser.feed(body)
        body = re.sub(r"\n[ \t]*\n+", "\n\n", "".join(parser.parts)).strip()
    meta = {k: raw.get(k) for k in (
        "id", "internetMessageId", "conversationId", "subject", "from", "toRecipients",
        "ccRecipients", "receivedDateTime", "lastModifiedDateTime", "isRead", "flag",
        "categories", "parentFolderId", "webLink", "hasAttachments", "importance")}
    # No attachment bytes are fetched. Quoted history is retained rather than destructively guessed away.
    return {"id": raw["id"], "metadata": meta, "body": body,
            "version": fingerprint({"metadata": meta, "body": body})}
