import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from jinja2 import Environment, PackageLoader, select_autoescape

from vintedbrands.config import settings
from vintedbrands.scraper import Article

jinja_env = Environment(
    loader=PackageLoader("vintedbrands", "templates"),
    autoescape=select_autoescape(["html"]),
)


def render_email(query: str, articles: list[Article]) -> tuple[str, str]:
    """Return (subject, html_body)."""
    subject = f"Vinted: {len(articles)} results for '{query}'"
    template = jinja_env.get_template("digest.html")
    html = template.render(query=query, articles=articles)
    return subject, html


def send(to: str, subject: str, html_body: str) -> None:
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = settings.email_from
    msg["To"] = to
    msg.attach(MIMEText(html_body, "html"))

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
        server.ehlo()
        server.starttls()
        server.login(settings.smtp_user, settings.smtp_password)
        server.sendmail(settings.email_from, to, msg.as_string())
