import { useEffect, useState } from "react";
import Box from "@cloudscape-design/components/box";
import Button from "@cloudscape-design/components/button";
import Container from "@cloudscape-design/components/container";
import ContentLayout from "@cloudscape-design/components/content-layout";
import FormField from "@cloudscape-design/components/form-field";
import Header from "@cloudscape-design/components/header";
import Input from "@cloudscape-design/components/input";
import SpaceBetween from "@cloudscape-design/components/space-between";
import { useNavigate, useParams } from "react-router-dom";
import EventFlowSteps from "../components/EventFlowSteps";
import { loadEvent, loadTicketCategories, saveRegistrationSettings, saveTicketCategories } from "../api/eventsApi";

const localValue = (value) => {
  if (!value) return "";
  const date = new Date(value);
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}T${String(date.getHours()).padStart(2, "0")}:${String(date.getMinutes()).padStart(2, "0")}`;
};
const isoValue = (value) => value ? new Date(value).toISOString() : null;

export default function TicketCategoriesPage() {
  const { eventId } = useParams(); const navigate = useNavigate();
  const [event, setEvent] = useState(null); const [categories, setCategories] = useState([]);
  const [settings, setSettings] = useState({ registration_starts_at: "", registration_ends_at: "", max_registrations: "" });
  const [loading, setLoading] = useState(true); const [saving, setSaving] = useState(false);
  useEffect(() => {
    let live = true;
    Promise.all([loadEvent(eventId), loadTicketCategories(eventId)]).then(([eventData, ticketData]) => {
      if (!live) return;
      setEvent(eventData); setCategories(ticketData.categories);
      setSettings({ registration_starts_at: localValue(eventData.registration_starts_at), registration_ends_at: localValue(eventData.registration_ends_at), max_registrations: eventData.max_registrations ?? "" });
    }).catch(() => {}).finally(() => { if (live) setLoading(false); });
    return () => { live = false; };
  }, [eventId]);

  const update = (index, key, value) => setCategories((items) => items.map((item, i) => i === index ? { ...item, [key]: value } : item));
  const add = () => setCategories((items) => [...items, { name: "", description: "", quantity: 50, registered: 0, seats_remaining: 50, is_active: true, sort_order: items.length }]);
  async function save() {
    setSaving(true);
    try {
      const ticketData = await saveTicketCategories(eventId, categories.map((category, sort_order) => ({ ...category, sort_order, quantity: Number(category.quantity) })));
      setCategories(ticketData.categories);
      const updatedEvent = await saveRegistrationSettings(eventId, {
        registration_starts_at: isoValue(settings.registration_starts_at),
        registration_ends_at: isoValue(settings.registration_ends_at),
        max_registrations: settings.max_registrations === "" ? null : Number(settings.max_registrations),
      });
      setEvent(updatedEvent);
    } catch { /* The backend error is displayed by the global Flashbar. */ }
    finally { setSaving(false); }
  }

  if (loading || !event) return <ContentLayout><Box textAlign="center" padding="xxl">Loading ticket categories…</Box></ContentLayout>;
  return <ContentLayout header={<Header variant="h1" description={event.name}>Ticket categories and capacity</Header>}>
    <SpaceBetween size="l">
      <EventFlowSteps activeStep={4} eventId={eventId} />
      <Container header={<Header variant="h2">Registration limits</Header>}>
        <div className="event-form-grid">
          <FormField label="Registration opens" description="Optional. Uses your browser's local time; stored as an absolute time."><input className="native-event-input" type="datetime-local" value={settings.registration_starts_at} onChange={(e) => setSettings((value) => ({ ...value, registration_starts_at: e.target.value }))} /></FormField>
          <FormField label="Registration closes" description="If blank, registration closes when the event starts."><input className="native-event-input" type="datetime-local" value={settings.registration_ends_at} onChange={(e) => setSettings((value) => ({ ...value, registration_ends_at: e.target.value }))} /></FormField>
          <FormField label="Maximum registrations for event" description="Optional overall cap across all ticket categories."><Input type="number" min={1} max={1000000} value={String(settings.max_registrations)} onChange={({ detail }) => setSettings((value) => ({ ...value, max_registrations: detail.value }))} /></FormField>
        </div>
      </Container>
      {categories.map((category, index) => <Container key={category.id || `new-${index}`} header={<Header variant="h2">{category.name || `Ticket category ${index + 1}`}</Header>}>
        <div className="event-form-grid">
          <FormField label="Category name"><Input value={category.name} onChange={({ detail }) => update(index, "name", detail.value)} maxLength={100} /></FormField>
          <FormField label="Quantity" description={`Confirmed: ${category.registered || 0} · Remaining: ${category.seats_remaining ?? category.quantity}`}><Input type="number" min={category.registered || 0} max={1000000} value={String(category.quantity)} onChange={({ detail }) => update(index, "quantity", detail.value)} /></FormField>
          <div className="event-form-wide"><FormField label="Description"><Input value={category.description || ""} onChange={({ detail }) => update(index, "description", detail.value)} maxLength={2000} /></FormField></div>
          <label className="event-checkbox"><input type="checkbox" checked={category.is_active} onChange={(e) => update(index, "is_active", e.target.checked)} />Available for registration</label>
        </div>
        <div className="form-builder-actions"><Button onClick={() => setCategories((items) => items.filter((_, i) => i !== index))}>Remove category</Button></div>
      </Container>)}
      <SpaceBetween direction="horizontal" size="s">
        <Button onClick={add}>Add category</Button>
        <Button loading={saving} variant="primary" onClick={save}>Save categories and limits</Button>
        <Button onClick={() => navigate(`/events/${eventId}/manage`)}>Participant management</Button>
      </SpaceBetween>
    </SpaceBetween>
  </ContentLayout>;
}
