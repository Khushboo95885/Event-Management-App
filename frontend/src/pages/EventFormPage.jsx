import { useEffect, useState } from "react";
import Button from "@cloudscape-design/components/button";
import Container from "@cloudscape-design/components/container";
import ContentLayout from "@cloudscape-design/components/content-layout";
import FormField from "@cloudscape-design/components/form-field";
import Header from "@cloudscape-design/components/header";
import Input from "@cloudscape-design/components/input";
import SpaceBetween from "@cloudscape-design/components/space-between";
import Textarea from "@cloudscape-design/components/textarea";
import { useNavigate, useParams } from "react-router-dom";
import { createEvent, loadEvent, updateEvent, uploadEventMedia } from "../api/eventsApi";
import { getAssetUrl } from "../api/http";
import EventFlowSteps from "../components/EventFlowSteps";

const localTimezone = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
const localToday = () => {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
};
const blankEvent = {
  name: "", description: "", category: "", event_date: "", start_time: "09:00", end_time: "17:00",
  event_timezone: localTimezone, is_online: false, venue: "", organizer_name: "", contact_email: "",
  contact_phone: "", promo_video_url: "", registration_starts_at: null, registration_ends_at: null, max_registrations: null,
};

export default function EventFormPage() {
  const { eventId } = useParams();
  const editing = Boolean(eventId);
  const navigate = useNavigate();
  const [form, setForm] = useState(blankEvent);
  const [banner, setBanner] = useState(null);
  const [logo, setLogo] = useState(null);
  const [gallery, setGallery] = useState([]);
  const [existingMedia, setExistingMedia] = useState({ banner_path: null, logo_path: null });
  const [loading, setLoading] = useState(editing);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!editing) return;
    let active = true;
    loadEvent(eventId)
      .then((event) => {
        if (!active) return;
        setForm({
          name: event.name, description: event.description, category: event.category,
          event_date: event.event_date, start_time: event.start_time, end_time: event.end_time,
          event_timezone: event.event_timezone, is_online: event.is_online, venue: event.venue,
          organizer_name: event.organizer_name, contact_email: event.contact_email,
          contact_phone: event.contact_phone, promo_video_url: event.promo_video_url || "",
          registration_starts_at: event.registration_starts_at, registration_ends_at: event.registration_ends_at,
          max_registrations: event.max_registrations,
        });
        setExistingMedia({ banner_path: event.banner_path, logo_path: event.logo_path });
      })
      .catch(() => {})
      .finally(() => setLoading(false));
    return () => { active = false; };
  }, [editing, eventId]);

  const change = (field, value) => setForm((current) => ({ ...current, [field]: value }));

  async function submit(event) {
    event.preventDefault();
    setSaving(true);
    try {
      const saved = editing ? await updateEvent(eventId, form) : await createEvent(form);
      if (!editing) navigate(`/events/${saved.id}/edit`, { replace: true });
      if (banner) await uploadEventMedia(saved.id, "banner", banner);
      if (logo) await uploadEventMedia(saved.id, "logo", logo);
      for (const image of gallery) await uploadEventMedia(saved.id, "gallery", image);
      navigate(`/events/${saved.id}/page`);
    } catch {
      // The response interceptor surfaces the backend error through Flashbar.
    } finally {
      setSaving(false);
    }
  }

  if (loading) return <div className="page-loading">Loading event…</div>;

  return (
      <ContentLayout header={<Header variant="h1" description="Save the details that appear on your event page.">{editing ? "Edit event" : "Create an event"}</Header>}>
        <form onSubmit={submit}>
          <SpaceBetween size="l">
            {editing && <EventFlowSteps activeStep={1} eventId={eventId} />}
            <Container header={<Header variant="h2">Event details</Header>}>
              <div className="event-form-grid">
                <FormField label="Event name" constraintText="Required"><Input value={form.name} onChange={({ detail }) => change("name", detail.value)} required maxLength={200} /></FormField>
                <FormField label="Category"><Input value={form.category} onChange={({ detail }) => change("category", detail.value)} maxLength={80} /></FormField>
                <div className="event-form-wide"><FormField label="Description"><Textarea value={form.description} onChange={({ detail }) => change("description", detail.value)} rows={5} /></FormField></div>
              </div>
            </Container>
            <Container header={<Header variant="h2">Date and location</Header>}>
              <div className="event-form-grid">
                <FormField label="Event date" constraintText={editing ? "Existing event dates can be in the past." : "Choose today or a future date."}><input className="native-event-input" type="date" min={editing ? undefined : localToday()} value={form.event_date} onChange={(e) => change("event_date", e.target.value)} required /></FormField>
                <FormField label="Start time"><input className="native-event-input" type="time" value={form.start_time} onChange={(e) => change("start_time", e.target.value)} required /></FormField>
                <FormField label="End time"><input className="native-event-input" type="time" value={form.end_time} onChange={(e) => change("end_time", e.target.value)} required /></FormField>
                <FormField label="Event time zone" description="IANA zone, such as Asia/Kolkata."><Input value={form.event_timezone} onChange={({ detail }) => change("event_timezone", detail.value)} required /></FormField>
                <FormField label="Venue or location" description="Leave blank for online-only events."><Input value={form.venue} onChange={({ detail }) => change("venue", detail.value)} maxLength={2000} /></FormField>
                <label className="event-checkbox"><input type="checkbox" checked={form.is_online} onChange={(e) => change("is_online", e.target.checked)} /><span>This is an online event</span></label>
              </div>
            </Container>
            <Container header={<Header variant="h2">Organizer and contact</Header>}>
              <div className="event-form-grid">
                <FormField label="Organizer name"><Input value={form.organizer_name} onChange={({ detail }) => change("organizer_name", detail.value)} maxLength={120} /></FormField>
                <FormField label="Contact email"><Input type="email" value={form.contact_email} onChange={({ detail }) => change("contact_email", detail.value)} maxLength={255} /></FormField>
                <FormField label="Contact phone"><Input value={form.contact_phone} onChange={({ detail }) => change("contact_phone", detail.value)} maxLength={30} /></FormField>
                <FormField label="Promotional video URL" description="Optional public video link."><Input type="url" value={form.promo_video_url} onChange={({ detail }) => change("promo_video_url", detail.value)} maxLength={2000} /></FormField>
              </div>
            </Container>
            <Container header={<Header variant="h2">Event media</Header>}>
              <div className="event-form-grid">
                <FormField label="Banner image" description="PNG, JPG, or WebP; up to 5 MB.">
                  {existingMedia.banner_path && <img className="event-media-preview" src={getAssetUrl(existingMedia.banner_path)} alt="Current event banner" />}
                  <input className="native-event-input" type="file" accept="image/png,image/jpeg,image/webp" onChange={(e) => setBanner(e.target.files?.[0] || null)} />
                </FormField>
                <FormField label="Event logo" description="PNG, JPG, or WebP; up to 5 MB.">
                  {existingMedia.logo_path && <img className="event-media-preview event-logo-preview" src={getAssetUrl(existingMedia.logo_path)} alt="Current event logo" />}
                  <input className="native-event-input" type="file" accept="image/png,image/jpeg,image/webp" onChange={(e) => setLogo(e.target.files?.[0] || null)} />
                </FormField>
                <div className="event-form-wide"><FormField label="Gallery images" description="Optional bonus: select multiple images.">
                  <input className="native-event-input" type="file" accept="image/png,image/jpeg,image/webp" multiple onChange={(e) => setGallery(Array.from(e.target.files || []))} />
                  {gallery.length > 0 && <span>{gallery.length} image(s) ready to upload</span>}
                </FormField></div>
              </div>
            </Container>
            <SpaceBetween direction="horizontal" size="s">
              <Button variant="primary" loading={saving}>{editing ? "Save changes" : "Create event"}</Button>
              <Button onClick={() => navigate("/dashboard")}>Cancel</Button>
            </SpaceBetween>
          </SpaceBetween>
        </form>
      </ContentLayout>
  );
}
