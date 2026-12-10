import { useEffect, useState } from "react";
import Button from "@cloudscape-design/components/button";
import Container from "@cloudscape-design/components/container";
import ContentLayout from "@cloudscape-design/components/content-layout";
import FormField from "@cloudscape-design/components/form-field";
import Header from "@cloudscape-design/components/header";
import Input from "@cloudscape-design/components/input";
import Select from "@cloudscape-design/components/select";
import SpaceBetween from "@cloudscape-design/components/space-between";
import Textarea from "@cloudscape-design/components/textarea";
import { useNavigate, useParams } from "react-router-dom";
import { loadEvent, loadLandingPage, publishEvent, saveLandingPage, uploadPageMedia } from "../api/eventsApi";
import { getAssetUrl } from "../api/http";
import EventFlowSteps from "../components/EventFlowSteps";

const types = ["about", "highlights", "schedule", "speakers", "sponsors", "venue", "faq", "contact"];
const titles = { about: "About the Event", highlights: "Highlights", schedule: "Event Schedule", speakers: "Speakers / Guests", sponsors: "Sponsors", venue: "Venue Details", faq: "FAQs", contact: "Contact Information" };
const emptyPage = { template_key: "classic", primary_color: "#0972d3", background_color: "#ffffff", font_family: "Inter, sans-serif", theme_config: {}, sections: [] };
const templateOptions = [{ label: "Classic", value: "classic" }, { label: "Modern", value: "modern" }];
const fontOptions = [{ label: "Inter", value: "Inter, sans-serif" }, { label: "Arial", value: "Arial, sans-serif" }, { label: "Georgia", value: "Georgia, serif" }];

export default function LandingPageBuilderPage() {
  const { eventId } = useParams(); const navigate = useNavigate();
  const [event, setEvent] = useState(null); const [page, setPage] = useState(emptyPage); const [busy, setBusy] = useState(true); const [saving, setSaving] = useState(false);
  useEffect(() => { let live = true; Promise.all([loadEvent(eventId), loadLandingPage(eventId)]).then(([e, p]) => { if (live) { setEvent(e); setPage({ ...emptyPage, ...p }); } }).catch(() => {}).finally(() => setBusy(false)); return () => { live = false; }; }, [eventId]);
  const updateSection = (index, field, value) => setPage((p) => ({ ...p, sections: p.sections.map((s, i) => i === index ? { ...s, [field]: value } : s) }));
  const updateItem = (si, ii, field, value) => setPage((p) => ({ ...p, sections: p.sections.map((s, i) => i === si ? { ...s, items: s.items.map((it, j) => j === ii ? { ...it, [field]: value } : it) } : s) }));
  const addSection = (type) => setPage((p) => ({ ...p, sections: [...p.sections, { section_type: type, heading: titles[type], body: "", is_visible: true, items: [] }] }));
  const moveSection = (index, delta) => setPage((p) => { const sections = [...p.sections]; const target = index + delta; if (target < 0 || target >= sections.length) return p; [sections[index], sections[target]] = [sections[target], sections[index]]; return { ...p, sections }; });
  async function save() { setSaving(true); try { const sections = page.sections.map((s, i) => ({ ...s, sort_order: i, items: s.items.map((it, j) => ({ ...it, sort_order: j })) })); await saveLandingPage(eventId, { ...page, sections }); setPage((p) => ({ ...p, sections })); return true; } catch { return false; } finally { setSaving(false); } }
  async function publish() { if (!(await save())) return; setSaving(true); try { const published = await publishEvent(eventId); navigate(`/e/${published.slug}`); } catch { /* Flashbar displays backend errors. */ } finally { setSaving(false); } }
  async function upload(si, ii, file) { if (!file) return; try { const result = await uploadPageMedia(eventId, file); updateItem(si, ii, "image_path", result.path); } catch { /* Flashbar displays backend errors. */ } }
  if (busy) return <div className="page-loading">Loading page builder…</div>;
  return <ContentLayout header={<Header variant="h1" description={event?.name}>Landing page builder</Header>}><SpaceBetween size="l"><EventFlowSteps activeStep={2} />
    <div className="landing-builder-grid"><SpaceBetween size="l">
    <Container header={<Header variant="h2">Appearance</Header>}><div className="event-form-grid">
      <FormField label="Template"><Select selectedOption={templateOptions.find((o) => o.value === page.template_key)} options={templateOptions} onChange={({ detail }) => setPage({ ...page, template_key: detail.selectedOption.value })} /></FormField>
      <FormField label="Font"><Select selectedOption={fontOptions.find((o) => o.value === page.font_family) || fontOptions[0]} options={fontOptions} onChange={({ detail }) => setPage({ ...page, font_family: detail.selectedOption.value })} /></FormField>
      <FormField label="Accent color"><input className="color-input" type="color" value={page.primary_color} onChange={(e) => setPage({ ...page, primary_color: e.target.value })} /></FormField>
      <FormField label="Background color"><input className="color-input" type="color" value={page.background_color} onChange={(e) => setPage({ ...page, background_color: e.target.value })} /></FormField>
    </div></Container>
    <Container header={<Header variant="h2" actions={<Select placeholder="Add a section" options={types.filter((t) => !page.sections.some((s) => s.section_type === t)).map((t) => ({ label: titles[t], value: t }))} onChange={({ detail }) => detail.selectedOption && addSection(detail.selectedOption.value)} />} >Page sections</Header>}>
      <SpaceBetween size="m">{page.sections.length === 0 && <p>Add sections to build the event page.</p>}{page.sections.map((section, si) => <Container key={`${section.section_type}-${si}`} header={<Header variant="h3" actions={<SpaceBetween direction="horizontal" size="xs"><Button onClick={() => moveSection(si, -1)} disabled={si === 0}>Up</Button><Button onClick={() => moveSection(si, 1)} disabled={si === page.sections.length - 1}>Down</Button><Button onClick={() => setPage((p) => ({ ...p, sections: p.sections.filter((_, i) => i !== si) }))}>Remove</Button></SpaceBetween>}>{titles[section.section_type]}</Header>}>
        <SpaceBetween size="s"><FormField label="Heading"><Input value={section.heading} onChange={({ detail }) => updateSection(si, "heading", detail.value)} /></FormField><FormField label="Text"><Textarea value={section.body} onChange={({ detail }) => updateSection(si, "body", detail.value)} rows={3} /></FormField><label className="event-checkbox"><input type="checkbox" checked={section.is_visible} onChange={(e) => updateSection(si, "is_visible", e.target.checked)} />Show this section in preview</label>
          {section.items.map((item, ii) => <div className="builder-item" key={ii}><Header variant="h4">Item {ii + 1}</Header><div className="event-form-grid"><FormField label="Title"><Input value={item.title || ""} onChange={({ detail }) => updateItem(si, ii, "title", detail.value)} /></FormField><FormField label="Subtitle"><Input value={item.subtitle || ""} onChange={({ detail }) => updateItem(si, ii, "subtitle", detail.value)} /></FormField><div className="event-form-wide"><FormField label="Details"><Textarea value={item.body || ""} onChange={({ detail }) => updateItem(si, ii, "body", detail.value)} rows={2} /></FormField></div><FormField label="Link URL"><Input type="url" value={item.link_url || ""} onChange={({ detail }) => updateItem(si, ii, "link_url", detail.value)} /></FormField><FormField label="Image"><input className="native-event-input" type="file" accept="image/png,image/jpeg,image/webp" onChange={(e) => upload(si, ii, e.target.files?.[0])} />{item.image_path && <img className="event-media-preview" src={getAssetUrl(item.image_path)} alt={item.title || "Section image"} />}</FormField></div><Button onClick={() => updateSection(si, "items", section.items.filter((_, i) => i !== ii))}>Remove item</Button></div>)}
          <Button onClick={() => updateSection(si, "items", [...section.items, { title: "", subtitle: "", body: "", image_path: null, link_url: null }])}>Add item</Button>
        </SpaceBetween>
      </Container>)}</SpaceBetween>
    </Container>
    </SpaceBetween><aside className="landing-live-preview" style={{ "--event-accent": page.primary_color, backgroundColor: page.background_color, fontFamily: page.font_family }}>
      <div className="landing-preview-toolbar">Live page preview <span>Draft</span></div>
      {event?.banner_path && <img className="builder-preview-banner" src={getAssetUrl(event.banner_path)} alt="Event banner preview" />}
      <div className="builder-preview-hero"><small>{event?.category || "EVENT"}</small><h2>{event?.name || "Your event title"}</h2><p>{event?.event_date} · {event?.start_time} ({event?.event_timezone})</p></div>
      {page.sections.filter((section) => section.is_visible).map((section, index) => <section className="builder-preview-section" key={`${section.section_type}-${index}`}><h3>{section.heading || titles[section.section_type]}</h3><p>{section.body || "Your section content will appear here."}</p>{section.items.slice(0, 2).map((item, itemIndex) => <div className="builder-preview-item" key={itemIndex}>{item.image_path && <img src={getAssetUrl(item.image_path)} alt="" />}<strong>{item.title || "Content item"}</strong><p>{item.subtitle || item.body}</p></div>)}</section>)}
    </aside></div>
    <SpaceBetween direction="horizontal" size="s"><Button variant="primary" loading={saving} onClick={save}>Save page</Button><Button onClick={() => navigate(`/events/${eventId}/page/preview`)}>Preview full page</Button><Button loading={saving} onClick={publish}>Publish event</Button><Button onClick={() => navigate("/dashboard")}>Dashboard</Button></SpaceBetween>
  </SpaceBetween></ContentLayout>;
}
