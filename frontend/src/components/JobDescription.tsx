import { Fragment, type ReactNode } from "react";

/**
 * Sources return job descriptions as HTML (Remotive) or plain text (Arbeitnow).
 * HTML is untrusted: it is parsed by the browser and rebuilt as React nodes
 * with a small allowlist, so no markup or attribute is ever injected as-is.
 */

const SKIP_TAGS = new Set([
  "script",
  "style",
  "iframe",
  "object",
  "embed",
  "svg",
  "noscript",
  "img",
  "video",
  "audio",
  "canvas",
  "form",
  "button",
  "input",
]);

const HAS_MARKUP = /<\/?[a-z][a-z0-9-]*(?:\s[^<>]*)?\/?>/i;
const HEADING_CLASS = /\bh[1-6]\b/;
const BLOCK_TAGS = /^(p|div|ul|ol|li|h[1-6]|table|section|article|blockquote|pre|hr)$/;

function safeHref(value: string | null): string | null {
  const href = value?.trim();
  return href && /^(https?:|mailto:)/i.test(href) ? href : null;
}

function isBlank(element: Element): boolean {
  return (element.textContent ?? "").replace(/\u00a0/g, " ").trim() === "";
}

function hasBlockChild(element: Element): boolean {
  return Array.from(element.children).some((child) =>
    BLOCK_TAGS.test(child.tagName.toLowerCase()),
  );
}

function renderNodes(nodes: ArrayLike<ChildNode>, parentKey: string): ReactNode[] {
  return Array.from(nodes).flatMap((node, index) => {
    const rendered = renderNode(node, `${parentKey}-${index}`);
    return rendered === null ? [] : [rendered];
  });
}

function renderNode(node: ChildNode, key: string): ReactNode {
  if (node.nodeType === Node.TEXT_NODE) {
    return node.textContent || null;
  }
  if (node.nodeType !== Node.ELEMENT_NODE) return null;

  const element = node as HTMLElement;
  const tag = element.tagName.toLowerCase();
  if (SKIP_TAGS.has(tag)) return null;
  if (tag === "br") return <br key={key} />;
  if (tag === "hr") return <hr key={key} className="my-6 border-rule" />;
  if (isBlank(element)) return null;

  const children = renderNodes(element.childNodes, key);
  if (children.length === 0) return null;

  if (tag === "a") {
    const href = safeHref(element.getAttribute("href"));
    return href ? (
      <a
        key={key}
        href={href}
        target="_blank"
        rel="noreferrer noopener"
        className="underline decoration-rule-strong underline-offset-4 hover:decoration-ink"
      >
        {children}
      </a>
    ) : (
      <Fragment key={key}>{children}</Fragment>
    );
  }
  if (tag === "strong" || tag === "b") {
    return (
      <strong key={key} className="font-semibold text-ink">
        {children}
      </strong>
    );
  }
  if (tag === "em" || tag === "i") {
    return <em key={key}>{children}</em>;
  }

  const className = element.getAttribute("class") ?? "";
  if (/^h[1-6]$/.test(tag) || (tag === "div" && HEADING_CLASS.test(className))) {
    return (
      <h3
        key={key}
        className="mt-6 font-serif text-[18px] font-semibold leading-snug text-ink first:mt-0"
      >
        {children}
      </h3>
    );
  }
  if (tag === "p") return <p key={key}>{children}</p>;
  if (tag === "ul") {
    return (
      <ul key={key} className="list-disc space-y-1.5 pl-5">
        {children}
      </ul>
    );
  }
  if (tag === "ol") {
    return (
      <ol key={key} className="list-decimal space-y-1.5 pl-5">
        {children}
      </ol>
    );
  }
  if (tag === "li") return <li key={key}>{children}</li>;

  // Un div che contiene solo testo o inline è un paragrafo; un wrapper con
  // blocchi annidati viene aperto, così non si perdono separazioni tra righe.
  if (tag === "div" && !hasBlockChild(element)) {
    return <p key={key}>{children}</p>;
  }
  return <Fragment key={key}>{children}</Fragment>;
}

function HtmlDescription({ html }: { html: string }) {
  const body = new DOMParser().parseFromString(html, "text/html").body;
  return <>{renderNodes(body.childNodes, "description")}</>;
}

function PlainDescription({ text }: { text: string }) {
  return (
    <>
      {text
        .split(/\n{2,}/)
        .map((paragraph) => paragraph.trim())
        .filter(Boolean)
        .map((paragraph, index) => (
          <p key={`paragraph-${index}`} className="whitespace-pre-line">
            {paragraph}
          </p>
        ))}
    </>
  );
}

function decodeEscapedMarkup(value: string): string {
  if (!/&(?:lt|gt|quot|#39|amp|nbsp);/i.test(value)) return value;
  const parsed = new DOMParser().parseFromString(value, "text/html");
  return parsed.documentElement.textContent ?? value;
}

export function JobDescription({ description }: { description: string }) {
  const text = decodeEscapedMarkup(description.trim());
  if (!text) return null;
  return (
    <div className="mt-3 space-y-4 text-[15px] leading-relaxed text-ink-soft">
      {HAS_MARKUP.test(text) ? <HtmlDescription html={text} /> : <PlainDescription text={text} />}
    </div>
  );
}
