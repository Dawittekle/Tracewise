"""Read-only DOM inspection helpers for Playwright pages."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from tracewise.core.application_model import FormSummary, PageElement

if TYPE_CHECKING:
    from playwright.async_api import Page

_INSPECT_DOM_SCRIPT = """
() => {
  const clean = (s) => (s || "").replace(/\\s+/g, " ").trim().slice(0, 200);
  const title = clean(document.title);
  const headings = Array.from(document.querySelectorAll("h1, h2, h3"))
    .map((el) => clean(el.innerText || el.textContent))
    .filter(Boolean)
    .slice(0, 30);

  const labelFor = (el) => {
    if (el.getAttribute("aria-label")) return clean(el.getAttribute("aria-label"));
    if (el.id) {
      const lbl = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
      if (lbl) return clean(lbl.innerText || lbl.textContent);
    }
    const parentLabel = el.closest("label");
    return parentLabel ? clean(parentLabel.innerText || parentLabel.textContent) : null;
  };

  const links = [];
  const elements = [];

  for (const a of Array.from(document.querySelectorAll("a[href]")).slice(0, 100)) {
    const href = a.getAttribute("href");
    if (href) links.push(href);
    elements.push({
      kind: "link",
      role: a.getAttribute("role") || "link",
      name: clean(a.getAttribute("aria-label") || a.innerText || a.textContent) || null,
      label: null,
      text: clean(a.innerText || a.textContent) || null,
      test_id: a.getAttribute("data-testid") || null,
      input_type: null,
      href: href || null,
    });
  }

  for (const btn of Array.from(
    document.querySelectorAll('button, input[type="submit"], input[type="button"]')
  ).slice(0, 50)) {
    const txt = clean(btn.innerText || btn.textContent || btn.getAttribute("value"));
    elements.push({
      kind: "button",
      role: btn.getAttribute("role") || "button",
      name: clean(btn.getAttribute("aria-label") || txt) || null,
      label: null,
      text: txt || null,
      test_id: btn.getAttribute("data-testid") || null,
      input_type: btn.getAttribute("type") || null,
      href: null,
    });
  }

  // Never read input.value so passwords or prefilled sensitive values stay uncollected.
  const controls = Array.from(
    document.querySelectorAll("input, select, textarea")
  ).slice(0, 80);
  for (const ctrl of controls) {
    const tag = ctrl.tagName.toLowerCase();
    const inputType = tag === "input" ? (ctrl.getAttribute("type") || "text").toLowerCase() : null;
    if (inputType === "hidden" || inputType === "submit" || inputType === "button") continue;
    const kind = tag === "select" ? "select" : tag === "textarea" ? "textarea" : "input";
    elements.push({
      kind,
      role: ctrl.getAttribute("role") || null,
      name: ctrl.getAttribute("name") || null,
      label: labelFor(ctrl),
      text: null,
      test_id: ctrl.getAttribute("data-testid") || null,
      input_type: inputType,
      href: null,
    });
  }

  const dialogs = Array.from(
    document.querySelectorAll('dialog[open], [role="dialog"]')
  ).slice(0, 10);
  for (const dlg of dialogs) {
    elements.push({
      kind: "dialog",
      role: "dialog",
      name: clean(dlg.getAttribute("aria-label")) || null,
      label: null,
      text: clean(dlg.innerText || dlg.textContent) || null,
      test_id: dlg.getAttribute("data-testid") || null,
      input_type: null,
      href: null,
    });
  }

  const forms = Array.from(document.querySelectorAll("form")).slice(0, 20).map((form) => ({
    action: form.getAttribute("action") || null,
    method: (form.getAttribute("method") || "GET").toUpperCase(),
    field_names: Array.from(form.querySelectorAll("input[name], select[name], textarea[name]"))
      .map((f) => f.getAttribute("name"))
      .filter(Boolean),
  }));

  return { title, headings, links, elements, forms };
}
"""


async def inspect_page(
    page: Page,
) -> tuple[str, list[str], list[str], list[PageElement], list[FormSummary]]:
    """Extract read-only DOM metadata from the currently loaded page."""
    raw: dict[str, Any] = await page.evaluate(_INSPECT_DOM_SCRIPT)
    title = str(raw.get("title") or "")
    headings = [str(h) for h in raw.get("headings") or []]
    raw_links = [str(link) for link in raw.get("links") or []]
    elements = [PageElement.model_validate(item) for item in raw.get("elements") or []]
    forms = [FormSummary.model_validate(item) for item in raw.get("forms") or []]
    return title, headings, raw_links, elements, forms
