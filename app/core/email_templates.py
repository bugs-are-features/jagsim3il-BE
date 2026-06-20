from pathlib import Path

EMAIL_TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates" / "email"
WEB_TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates" / "web"


def _render_template(template_dir: Path, template_name: str, **context: str) -> str:
    template_path = template_dir / f"{template_name}.html"
    content = template_path.read_text(encoding="utf-8")
    for key, value in context.items():
        content = content.replace(f"{{{{{key}}}}}", value)
    return content


def render_email_template(template_name: str, **context: str) -> str:
    return _render_template(EMAIL_TEMPLATE_DIR, template_name, **context)


def render_web_template(template_name: str, **context: str) -> str:
    return _render_template(WEB_TEMPLATE_DIR, template_name, **context)
