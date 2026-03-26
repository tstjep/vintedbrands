import typer

from vintedbrands import scraper, mailer
from vintedbrands.brands import BRANDS
from vintedbrands.config import settings

app = typer.Typer(help="Scrape Vinted articles and send email digests.")


@app.command()
def scan(
    to: str = typer.Option("", "--to", "-t", help="Recipient email (overrides .env)"),
    limit: int = typer.Option(96, "--limit", "-l", help="Max results per brand"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Print results, don't send email"),
) -> None:
    """Scrape all tracked brands and email the combined results."""
    recipient = to or settings.email_to

    typer.echo(f"Scraping {len(BRANDS)} brands...")
    articles = scraper.scrape_brands(BRANDS, limit_per_brand=limit)
    typer.echo(f"Found {len(articles)} unique article(s).")

    if dry_run:
        for a in articles:
            typer.echo(f"  [{a.price:>10}] {a.brand} — {a.title} — {a.url}")
        return

    if not recipient:
        typer.echo("Error: no recipient. Pass --to or set EMAIL_TO in .env", err=True)
        raise typer.Exit(1)

    subject, html = mailer.render_email("tracked brands", articles)
    mailer.send(recipient, subject, html)
    typer.echo(f"Email sent to {recipient}.")


if __name__ == "__main__":
    app()
