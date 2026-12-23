from html.parser import HTMLParser
from html import escape

ALLOWED_TAGS = {"p", "h2", "h3", "h4", "strong", "b", "em", "i", "u", "ul", "ol", "li", "blockquote", "a", "br", "hr"}
VOID_TAGS = {"br", "hr"}


class ArticleHTMLSanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.stack = []

    def handle_starttag(self, tag, attrs):
        if tag not in ALLOWED_TAGS:
            return
        if tag == "a":
            href = next((value for key, value in attrs if key == "href"), "") or ""
            if href.startswith(("http://", "https://", "mailto:", "#")) or (href.startswith("/") and not href.startswith("//")):
                self.parts.append(f'<a href="{escape(href, quote=True)}" rel="nofollow noopener">')
            else:
                self.parts.append("<a>")
        else:
            self.parts.append(f"<{tag}>")
        if tag not in VOID_TAGS:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in VOID_TAGS:
            return
        if tag in self.stack:
            while self.stack:
                current = self.stack.pop()
                self.parts.append(f"</{current}>")
                if current == tag:
                    break

    def handle_data(self, data):
        self.parts.append(escape(data))

    def close(self):
        super().close()
        while self.stack:
            self.parts.append(f"</{self.stack.pop()}>")


def sanitize_article_html(value):
    parser = ArticleHTMLSanitizer()
    parser.feed(value or "")
    parser.close()
    return "".join(parser.parts)
