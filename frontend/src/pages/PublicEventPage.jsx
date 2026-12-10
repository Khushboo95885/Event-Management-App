import { useEffect, useState } from "react";
import ContentLayout from "@cloudscape-design/components/content-layout";
import Header from "@cloudscape-design/components/header";
import { useParams } from "react-router-dom";
import { loadPublicEvent } from "../api/eventsApi";
import { getAssetUrl } from "../api/http";

const headings = { about: "About the Event", highlights: "Highlights", schedule: "Event Schedule", speakers: "Speakers / Guests", sponsors: "Sponsors", venue: "Venue Details", faq: "FAQs", contact: "Contact Information" };
export default function PublicEventPage() {
  const { slug } = useParams(); const [data, setData] = useState(null);
  useEffect(() => { let live = true; loadPublicEvent(slug).then((value) => { if (live) setData(value); }).catch(() => {}); return () => { live = false; }; }, [slug]);
  if (!data) return <ContentLayout><p>Loading event…</p></ContentLayout>;
  const { event, page } = data;
  return <ContentLayout><main className={`landing-preview landing-${page.template_key}`} style={{ "--event-accent": page.primary_color, backgroundColor: page.background_color, fontFamily: page.font_family }}>
    {event.banner_path && <img className="preview-banner" src={getAssetUrl(event.banner_path)} alt="Event banner" />}
    <section className="preview-hero">{event.logo_path && <img className="preview-logo" src={getAssetUrl(event.logo_path)} alt="Event logo" />}<p className="preview-kicker">{event.category}</p><h1>{event.name}</h1><p>{event.event_date} · {event.start_time}–{event.end_time} ({event.event_timezone})</p><p>{event.is_online ? "Online event" : event.venue}</p><p>{event.description}</p></section>
    {page.sections.filter((s) => s.is_visible).map((section, i) => <section className="preview-section" key={`${section.section_type}-${i}`}><h2>{section.heading || headings[section.section_type]}</h2><p>{section.body}</p><div className="preview-cards">{section.items.map((item, j) => <article className="preview-card" key={j}>{item.image_path && <img src={getAssetUrl(item.image_path)} alt={item.title || ""} />}<h3>{item.title}</h3>{item.subtitle && <strong>{item.subtitle}</strong>}<p>{item.body}</p>{item.link_url && <a href={item.link_url} target="_blank" rel="noreferrer">More information</a>}</article>)}</div></section>)}
    <footer>Contact {event.contact_email}{event.contact_phone && ` · ${event.contact_phone}`}</footer>
  </main></ContentLayout>;
}
