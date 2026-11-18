import { ExternalLink, Mail, MapPin, Phone } from "lucide-react";
import { type ReactNode, useEffect, useState } from "react";
import { api } from "../lib/api";
import { cn } from "../lib/cn";
import { safeExternalUrl } from "../lib/safety";
import type { CvContent, CvVersion } from "../types";

function initials(name: string): string {
  return (
    name
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((part) => part[0]?.toUpperCase() ?? "")
      .join("") || "CV"
  );
}

function displayLink(value: string): string {
  return value.replace(/^https?:\/\//i, "").replace(/\/$/, "");
}

function hrefFor(value: string): string | null {
  return safeExternalUrl(/^https?:\/\//i.test(value) ? value : `https://${value}`);
}

function SectionHeading({ children }: { children: ReactNode }) {
  return (
    <div className="flex items-center gap-2.5">
      <span className="size-1.5 rounded-full bg-pop" aria-hidden />
      <h3 className="font-sans text-[10px] font-semibold uppercase tracking-[0.2em] text-ink">
        {children}
      </h3>
      <span className="h-px flex-1 bg-rule" aria-hidden />
    </div>
  );
}

function EmptySheet() {
  return (
    <article className="sheet w-full max-w-[820px] px-8 py-12 text-center">
      <p className="font-serif text-[18px] text-ink">Contenuto non disponibile</p>
      <p className="mx-auto mt-2 max-w-[42ch] text-[13px] leading-relaxed text-ink-soft">
        Il parser non ha riconosciuto sezioni in questa versione. Carica un PDF con testo
        selezionabile oppure controlla i warning del parsing.
      </p>
    </article>
  );
}

export function CvSheet({ cv }: { cv: CvVersion }) {
  const content: CvContent = cv.content;
  const [photo, setPhoto] = useState<string | undefined>(content.photo);

  useEffect(() => {
    setPhoto(content.photo);
    if (content.photo) return;
    let active = true;
    api
      .getCvPhoto(cv.id)
      .then((value) => {
        if (active && value) setPhoto(value);
      })
      .catch(() => undefined);
    return () => {
      active = false;
    };
  }, [cv.id, content.photo]);

  const tailoredSections = content.tailoredSections ?? [];
  const hasContent = Boolean(
    content.summary.text ||
      content.experience.length ||
      content.skills.length ||
      content.education.length ||
      content.languages.length ||
      content.sections.length ||
      tailoredSections.length,
  );

  if (!hasContent) return <EmptySheet />;

  const contacts: ReactNode[] = [];
  if (content.location) {
    contacts.push(
      <span key="location" className="inline-flex items-center gap-1.5">
        <MapPin size={12} aria-hidden />
        {content.location}
      </span>,
    );
  }
  if (content.email) {
    contacts.push(
      <a key="email" href={`mailto:${content.email}`} className="inline-flex items-center gap-1.5 hover:text-ink">
        <Mail size={12} aria-hidden />
        {content.email}
      </a>,
    );
  }
  if (content.phone) {
    contacts.push(
      <a
        key="phone"
        href={`tel:${content.phone.replace(/[^\d+]/g, "")}`}
        className="inline-flex items-center gap-1.5 hover:text-ink"
      >
        <Phone size={12} aria-hidden />
        {content.phone}
      </a>,
    );
  }

  return (
    <article
      className="sheet relative w-full max-w-[820px] overflow-hidden"
      aria-label={`Anteprima ${cv.label}`}
    >
      <span
        className="absolute inset-y-0 left-0 z-10 w-1 bg-gradient-to-b from-pop via-marker to-transparent"
        aria-hidden
      />
      <div className="cv-canvas pointer-events-none absolute inset-x-0 top-0 h-52" aria-hidden />

      <header className="relative px-6 pt-8 sm:px-10 sm:pt-10">
        <div className="flex flex-col gap-5 sm:flex-row sm:items-start sm:gap-7">
          <div className="shrink-0">
            {photo ? (
              <img
                src={photo}
                alt={`Foto profilo di ${content.fullName}`}
                className="size-24 rounded-2xl border-4 border-surface object-cover shadow-sm sm:size-28"
              />
            ) : (
              <div
                className="flex size-24 items-center justify-center rounded-2xl border-4 border-surface bg-ink font-serif text-[30px] text-surface shadow-sm sm:size-28"
                aria-hidden
              >
                {initials(content.fullName)}
              </div>
            )}
          </div>

          <div className="min-w-0 flex-1 sm:pt-1">
            <p className="font-sans text-[10px] font-semibold uppercase tracking-[0.22em] text-pop">
              Curriculum vitae
            </p>
            <h2 className="mt-1.5 text-[30px] leading-[1.05] sm:text-[36px]">
              {content.fullName}
            </h2>
            {content.headline ? (
              <p className="mt-2 max-w-[46ch] text-[15px] leading-snug text-ink-soft">
                {content.headline}
              </p>
            ) : null}

            {contacts.length > 0 ? (
              <div className="mt-4 flex flex-wrap gap-x-4 gap-y-1.5 text-[11px] text-ink-soft">
                {contacts}
              </div>
            ) : null}

            {content.links.length > 0 ? (
              <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1.5 text-[11px] text-ink-soft">
                {content.links.map((link) => {
                  const href = hrefFor(link);
                  return href ? (
                    <a
                      key={link}
                      href={href}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1.5 hover:text-ink"
                    >
                      <ExternalLink size={11} aria-hidden />
                      {displayLink(link)}
                    </a>
                  ) : (
                    // A link that fails validation is shown as text, never as an anchor.
                    <span key={link} className="text-ink-soft">
                      {displayLink(link)}
                    </span>
                  );
                })}
              </div>
            ) : null}
          </div>
        </div>
      </header>

      <div className="relative mt-8 grid gap-8 border-t border-rule px-6 py-8 sm:px-10 md:grid-cols-[minmax(0,1.5fr)_minmax(0,0.9fr)]">
        <div className="space-y-8">
          {content.summary.text ? (
            <section>
              <SectionHeading>Profilo</SectionHeading>
              <p
                className={cn(
                  "mt-3 font-serif text-[15px] leading-[1.7]",
                  content.summary.highlighted && "mark px-0.5",
                )}
              >
                {content.summary.text}
              </p>
            </section>
          ) : null}

          {content.experience.length > 0 ? (
            <section>
              <SectionHeading>Esperienza</SectionHeading>
              <div className="mt-4">
                {content.experience.map((entry, index) => (
                  <div
                    key={`${entry.role}-${entry.company}-${index}`}
                    className="relative border-l border-rule pb-6 pl-5 last:pb-0"
                  >
                    <span
                      className="absolute -left-[5px] top-1.5 size-2 rounded-full border-2 border-surface bg-pop"
                      aria-hidden
                    />
                    <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
                      <p className="font-serif text-[16px] font-semibold leading-snug text-ink">
                        {entry.role}
                      </p>
                      {entry.period ? (
                        <span className="rounded-full bg-paper px-2 py-0.5 text-[10px] tabular-nums text-ink-soft">
                          {entry.period}
                        </span>
                      ) : null}
                    </div>
                    {entry.company ? (
                      <p className="mt-0.5 text-[11px] font-semibold uppercase tracking-[0.1em] text-pop">
                        {entry.company}
                      </p>
                    ) : null}
                    {entry.lines.length > 0 ? (
                      <ul className="mt-2.5 space-y-1.5">
                        {entry.lines.map((line, lineIndex) => (
                          <li key={`${line.text}-${lineIndex}`} className="flex gap-2">
                            <span
                              className="mt-[8px] size-1 shrink-0 rounded-full bg-rule-strong"
                              aria-hidden
                            />
                            <span
                              className={cn(
                                "font-serif text-[14px] leading-[1.65]",
                                line.highlighted && "mark px-0.5",
                              )}
                            >
                              {line.text}
                            </span>
                          </li>
                        ))}
                      </ul>
                    ) : null}
                  </div>
                ))}
              </div>
            </section>
          ) : null}

          {content.sections.map((section) => (
            <section key={section.title}>
              <SectionHeading>{section.title}</SectionHeading>
              <ul className="mt-3 space-y-1.5">
                {section.lines.map((line, index) => (
                  <li
                    key={`${line}-${index}`}
                    className="flex gap-2 font-serif text-[14px] leading-[1.65]"
                  >
                    <span
                      className="mt-[8px] size-1 shrink-0 rounded-full bg-rule-strong"
                      aria-hidden
                    />
                    {line}
                  </li>
                ))}
              </ul>
            </section>
          ))}

          {tailoredSections.length > 0 ? (
            <section>
              <SectionHeading>Adattamento per l'annuncio</SectionHeading>
              <div className="mt-3 space-y-4 rounded-xl border border-marker bg-marker-soft/50 p-4">
                {tailoredSections.map((section, sectionIndex) => (
                  <div key={`${section.title}-${sectionIndex}`}>
                    <h4 className="font-sans text-[10px] font-semibold uppercase tracking-[0.16em] text-ink">
                      {section.title}
                    </h4>
                    <ul className="mt-2 space-y-1.5">
                      {section.lines.map((line, index) => (
                        <li
                          key={`${line}-${index}`}
                          className="flex gap-2 font-serif text-[14px] leading-[1.65]"
                        >
                          <span
                            className="mt-[8px] size-1 shrink-0 rounded-full bg-pop"
                            aria-hidden
                          />
                          {line}
                        </li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            </section>
          ) : null}
        </div>

        <aside className="space-y-7 md:border-l md:border-rule md:pl-7">
          {content.skills.length > 0 ? (
            <section>
              <SectionHeading>Competenze</SectionHeading>
              <div className="mt-3 flex flex-wrap gap-1.5">
                {content.skills.map((skill) => {
                  const highlighted = content.highlightedSkills.includes(skill);
                  return (
                    <span
                      key={skill}
                      className={cn(
                        "rounded-full border px-2.5 py-1 text-[11px] leading-none",
                        highlighted
                          ? "border-marker bg-marker-soft text-ink"
                          : "border-rule bg-paper/70 text-ink-soft",
                      )}
                    >
                      {skill}
                    </span>
                  );
                })}
              </div>
            </section>
          ) : null}

          {content.languages.length > 0 ? (
            <section>
              <SectionHeading>Lingue</SectionHeading>
              <div className="mt-3 space-y-2">
                {content.languages.map((language) => (
                  <div
                    key={language.language}
                    className="flex items-baseline justify-between gap-3 text-[12px]"
                  >
                    <span className="font-medium text-ink">{language.language}</span>
                    {language.level ? (
                      <span className="text-right text-ink-soft">{language.level}</span>
                    ) : null}
                  </div>
                ))}
              </div>
            </section>
          ) : null}

          {content.education.length > 0 ? (
            <section>
              <SectionHeading>Formazione</SectionHeading>
              <ul className="mt-3 space-y-2">
                {content.education.map((entry) => (
                  <li key={entry} className="flex gap-2 font-serif text-[13px] leading-[1.55]">
                    <span
                      className="mt-[7px] size-1 shrink-0 rounded-full bg-rule-strong"
                      aria-hidden
                    />
                    {entry}
                  </li>
                ))}
              </ul>
            </section>
          ) : null}
        </aside>
      </div>
    </article>
  );
}
