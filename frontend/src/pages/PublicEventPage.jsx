import { useEffect, useRef, useState } from "react";
import Box from "@cloudscape-design/components/box";
import Button from "@cloudscape-design/components/button";
import ContentLayout from "@cloudscape-design/components/content-layout";
import FormField from "@cloudscape-design/components/form-field";
import Header from "@cloudscape-design/components/header";
import Input from "@cloudscape-design/components/input";
import Select from "@cloudscape-design/components/select";
import SpaceBetween from "@cloudscape-design/components/space-between";
import SectionBody from "../components/SectionBody";
import { useParams } from "react-router-dom";
import { loadPublicEvent, submitPublicRegistration } from "../api/eventsApi";
import { getAssetUrl } from "../api/http";

const headings = { about: "About the Event", highlights: "Highlights", schedule: "Event Schedule", speakers: "Speakers / Guests", sponsors: "Sponsors", venue: "Venue Details", faq: "FAQs", contact: "Contact Information" };
const newIdempotencyKey = () => {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID();
  const bytes = new Uint8Array(16);
  if (globalThis.crypto?.getRandomValues) globalThis.crypto.getRandomValues(bytes);
  else for (let index = 0; index < bytes.length; index += 1) bytes[index] = Math.floor(Math.random() * 256);
  bytes[6] = (bytes[6] & 0x0f) | 0x40; bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = [...bytes].map((byte) => byte.toString(16).padStart(2, "0")).join("");
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
};
function storedIdempotencyKey(slug) {
  const storageKey = `eventflow-registration-${slug}`;
  try {
    let value = sessionStorage.getItem(storageKey);
    if (!value) { value = newIdempotencyKey(); sessionStorage.setItem(storageKey, value); }
    return { value, storageKey };
  } catch { return { value: newIdempotencyKey(), storageKey: null }; }
}

function DynamicField({ field, value, onChange, errorText, clearError }) {
  const fieldId = `registration-${field.field_key}`;
  if (field.field_type === "long_text") return <FormField label={field.label} constraintText={field.is_required ? "Required" : undefined}>
    <textarea id={fieldId} className="native-event-input" rows={4} required={field.is_required} maxLength={10000} placeholder={field.placeholder} value={value || ""} onChange={(event) => onChange(event.target.value)} />
  </FormField>;
  if (field.field_type === "dropdown") return <FormField label={field.label} constraintText={field.is_required ? "Required" : undefined}>
    <select id={fieldId} className="native-event-input" required={field.is_required} value={value || ""} onChange={(event) => onChange(event.target.value)}>
      <option value="">Choose an option</option>{field.options.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
    </select>
  </FormField>;
  if (field.field_type === "radio" || field.field_type === "checkbox") {
    const selected = field.field_type === "checkbox" ? (Array.isArray(value) ? value : []) : value || "";
    return <fieldset className="registration-choice-field"><legend>{field.label}{field.is_required ? " *" : ""}</legend>
      {field.options.map((option, index) => <label className="event-checkbox" key={option.value}>
        <input type={field.field_type} name={fieldId} value={option.value}
          checked={field.field_type === "checkbox" ? selected.includes(option.value) : selected === option.value}
          required={field.is_required && (field.field_type === "radio" ? index === 0 : selected.length === 0 && index === 0)}
          onChange={(event) => {
            if (field.field_type === "radio") onChange(event.target.value);
            else onChange(event.target.checked ? [...selected, option.value] : selected.filter((item) => item !== option.value));
          }} />{option.label}
      </label>)}
    </fieldset>;
  }
  const type = field.field_type === "number" ? "number" : field.field_type === "date" ? "date" : field.field_type === "phone" ? "tel" : field.field_type === "email" ? "email" : "text";
  return <FormField label={field.label} constraintText={!errorText && field.is_required ? "Required" : undefined} errorText={errorText}>
    <Input id={fieldId} type={type} required={field.is_required} value={value ?? ""} placeholder={field.placeholder}
      min={field.field_type === "number" ? field.validation_rules?.min : undefined}
      max={field.field_type === "number" ? field.validation_rules?.max : undefined}
      minLength={field.validation_rules?.min_length} maxLength={field.validation_rules?.max_length || (field.field_key === "full_name" ? 200 : field.field_type === "email" ? 255 : field.field_type === "phone" ? 30 : 1000)}
      onChange={({ detail }) => { clearError?.(); onChange(field.field_type === "number" && detail.value !== "" ? Number(detail.value) : detail.value); }} />
  </FormField>;
}

export default function PublicEventPage() {
  const { slug } = useParams();
  const [data, setData] = useState(null); const [loading, setLoading] = useState(true); const [answers, setAnswers] = useState({});
  const [categoryId, setCategoryId] = useState(""); const [submitting, setSubmitting] = useState(false); const [confirmation, setConfirmation] = useState(null);
  const [phoneErrors, setPhoneErrors] = useState({});
  const idempotencyKey = useRef(null);
  if (!idempotencyKey.current) idempotencyKey.current = storedIdempotencyKey(slug);
  useEffect(() => {
    let live = true;
    idempotencyKey.current = storedIdempotencyKey(slug);
    setData(null); setAnswers({}); setConfirmation(null); setPhoneErrors({});
    loadPublicEvent(slug).then((value) => {
      if (!live) return;
      setData(value);
      const first = value.ticket_categories?.find((item) => item.available);
      setCategoryId(first ? String(first.id) : "");
    }).catch(() => {}).finally(() => { if (live) setLoading(false); });
    return () => { live = false; };
  }, [slug]);

  async function submit(event) {
    event.preventDefault();
    if (!categoryId || !data?.registration_form) return;
    const errors = {};
    for (const field of data.registration_form.fields) {
      if (field.field_type !== "phone") continue;
      const value = answers[field.field_key];
      const digits = typeof value === "string" ? value.replace(/\D/g, "").length : 0;
      if (value && (!/^\+?[0-9][0-9 .()\-]{5,24}$/.test(value) || digits < 7 || digits > 15)) {
        errors[field.field_key] = `Enter a valid phone number for ${field.label}.`;
      }
    }
    setPhoneErrors(errors);
    if (Object.keys(errors).length) return;
    setSubmitting(true);
    try {
      const result = await submitPublicRegistration(slug, { ticket_category_id: Number(categoryId), answers }, idempotencyKey.current.value);
      setConfirmation(result);
      if (idempotencyKey.current.storageKey) sessionStorage.removeItem(idempotencyKey.current.storageKey);
    } catch {
      /* Backend errors appear in the global Flashbar; refresh seat counts after a capacity race. */
      loadPublicEvent(slug).then((updated) => {
        setData(updated);
        if (!updated.ticket_categories?.some((item) => String(item.id) === categoryId && item.available)) {
          setCategoryId(String(updated.ticket_categories?.find((item) => item.available)?.id || ""));
        }
      }).catch(() => {});
    }
    finally { setSubmitting(false); }
  }

  if (loading) return <ContentLayout><Box textAlign="center" padding="xxl">Loading event…</Box></ContentLayout>;
  if (!data) return <ContentLayout header={<Header variant="h1">Event unavailable</Header>}><p>This event is unpublished, cancelled, or no longer available.</p></ContentLayout>;
  const { event, page } = data;
  return <ContentLayout header={<Header variant="h1">{event.name}</Header>}>
    <main className={`landing-preview landing-${page.template_key}`} style={{ "--event-accent": page.primary_color, backgroundColor: page.background_color, fontFamily: page.font_family }}>
      {event.banner_path && <img className="preview-banner" src={getAssetUrl(event.banner_path)} alt={`${event.name} banner`} />}
      <section className="preview-hero">
        {event.logo_path && <img className="preview-logo" src={getAssetUrl(event.logo_path)} alt={`${event.name} logo`} />}
        <p className="preview-kicker">{event.category}</p><h1>{event.name}</h1>
        <p>{event.event_date} · {event.start_time}–{event.end_time} ({event.event_timezone})</p>
        <p>{event.is_online ? "Online event" : event.venue}</p><p>{event.description}</p>
        {event.promo_video_url && <p><a href={event.promo_video_url} target="_blank" rel="noreferrer">Watch the event video</a></p>}
      </section>
      {page.sections.filter((section) => section.is_visible).map((section, index) => <section className="preview-section" key={`${section.section_type}-${index}`}>
        <h2>{section.heading || headings[section.section_type]}</h2><SectionBody section={section} />
        <div className="preview-cards">{section.items.map((item, itemIndex) => <article className="preview-card" key={item.id || itemIndex}>
          {item.image_path && <img src={getAssetUrl(item.image_path)} alt={item.title || ""} />}<h3>{item.title}</h3>
          {item.subtitle && <strong>{item.subtitle}</strong>}<p>{item.body}</p>
          {item.link_url && <a href={item.link_url} target="_blank" rel="noreferrer">More information</a>}
        </article>)}</div>
      </section>)}
      <footer>Contact {event.contact_email}{event.contact_phone && ` · ${event.contact_phone}`}</footer>
      <section className="public-registration-section" aria-labelledby="register-heading">
        {confirmation ? <ContainerConfirmation event={event} confirmation={confirmation} /> : <>
          <h2 id="register-heading">Register for this event</h2>
          {!data.registration_open ? <p role="status">{data.registration_closed_reason || "Registration is closed."}</p> : !data.registration_form ? <p role="status">Registration is not set up yet. Please try again later.</p> : <form onSubmit={submit}>
            <SpaceBetween size="m">
              <FormField label="Ticket category"><Select selectedOption={data.ticket_categories.find((item) => String(item.id) === categoryId) ? { label: `${data.ticket_categories.find((item) => String(item.id) === categoryId).name} · ${data.ticket_categories.find((item) => String(item.id) === categoryId).seats_remaining} left`, value: categoryId } : null}
                options={data.ticket_categories.filter((item) => item.available).map((item) => ({ label: `${item.name} · ${item.seats_remaining} left`, value: String(item.id) }))}
                onChange={({ detail }) => setCategoryId(detail.selectedOption?.value || "")} />
              </FormField>
              {data.registration_form.fields.map((field) => <DynamicField key={field.field_key} field={field} value={answers[field.field_key]} errorText={phoneErrors[field.field_key]} clearError={() => setPhoneErrors((current) => ({ ...current, [field.field_key]: undefined }))} onChange={(value) => setAnswers((current) => ({ ...current, [field.field_key]: value }))} />)}
              <Button variant="primary" loading={submitting} disabled={!categoryId}>Complete free registration</Button>
            </SpaceBetween>
          </form>}
        </>}
      </section>
    </main>
  </ContentLayout>;
}

function ContainerConfirmation({ event, confirmation }) {
  return <div className="registration-confirmation" role="status"><h2>You're registered</h2>
    <p>Your registration for {event.name} is confirmed.</p>
    <p>Registration ID: <strong>{confirmation.registration_code}</strong></p>
    <p>A confirmation email will be sent if the organizer has configured email delivery.</p>
  </div>;
}
