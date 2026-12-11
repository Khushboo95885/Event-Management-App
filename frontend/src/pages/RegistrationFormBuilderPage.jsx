import { useEffect, useState } from "react";
import Box from "@cloudscape-design/components/box";
import Button from "@cloudscape-design/components/button";
import Container from "@cloudscape-design/components/container";
import ContentLayout from "@cloudscape-design/components/content-layout";
import FormField from "@cloudscape-design/components/form-field";
import Header from "@cloudscape-design/components/header";
import Input from "@cloudscape-design/components/input";
import Select from "@cloudscape-design/components/select";
import SpaceBetween from "@cloudscape-design/components/space-between";
import { useNavigate, useParams } from "react-router-dom";
import EventFlowSteps from "../components/EventFlowSteps";
import { loadEvent, loadRegistrationForm, publishRegistrationForm, saveRegistrationForm } from "../api/eventsApi";

const fieldTypes = [
  { label: "Short text", value: "short_text" }, { label: "Long text", value: "long_text" },
  { label: "Email", value: "email" }, { label: "Phone", value: "phone" }, { label: "Number", value: "number" },
  { label: "Dropdown", value: "dropdown" }, { label: "Radio buttons", value: "radio" },
  { label: "Checkboxes", value: "checkbox" }, { label: "Date", value: "date" },
];
const makeKey = (label) => label.toLowerCase().trim().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "").slice(0, 70) || "custom_field";
const optionList = (text) => {
  const seen = new Set();
  return [...new Set(text.split(/\r?\n/).map((item) => item.trim()).filter(Boolean))].map((label, index) => {
    const base = makeKey(label) || `option_${index + 1}`;
    let value = base; let suffix = 2;
    while (seen.has(value)) value = `${base}_${suffix++}`;
    seen.add(value);
    return { label, value };
  });
};

export default function RegistrationFormBuilderPage() {
  const { eventId } = useParams();
  const navigate = useNavigate();
  const [event, setEvent] = useState(null);
  const [form, setForm] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    let live = true;
    Promise.all([loadEvent(eventId), loadRegistrationForm(eventId)])
      .then(([eventData, formData]) => { if (live) { setEvent(eventData); setForm(formData); } })
      .catch(() => {})
      .finally(() => { if (live) setLoading(false); });
    return () => { live = false; };
  }, [eventId]);

  const changeField = (index, key, value) => setForm((current) => ({
    ...current,
    fields: current.fields.map((field, i) => i === index ? { ...field, [key]: value } : field),
  }));
  const addField = () => {
    const index = form.fields.length + 1;
    const label = `Question ${index}`;
    const used = new Set(form.fields.map((field) => field.field_key));
    let key = makeKey(label);
    let suffix = 2;
    while (used.has(key)) key = `${makeKey(label)}_${suffix++}`;
    setForm((current) => ({ ...current, fields: [...current.fields, {
      label, field_key: key, field_type: "short_text", is_required: false, sort_order: index,
      placeholder: "", validation_rules: {}, options: [],
    }] }));
  };
  const move = (index, delta) => setForm((current) => {
    const fields = [...current.fields];
    const target = index + delta;
    if (target < 0 || target >= fields.length) return current;
    [fields[index], fields[target]] = [fields[target], fields[index]];
    return { ...current, fields: fields.map((field, sort_order) => ({ ...field, sort_order })) };
  });

  async function save() {
    setSaving(true);
    try {
      const saved = await saveRegistrationForm(eventId, { fields: form.fields.map((field, sort_order) => ({ ...field, sort_order })) });
      setForm(saved);
      return true;
    } catch { return false; }
    finally { setSaving(false); }
  }
  async function publish() {
    if (!(await save())) return;
    setSaving(true);
    try { setForm(await publishRegistrationForm(eventId)); }
    catch { /* Backend errors appear in the global Flashbar. */ }
    finally { setSaving(false); }
  }

  if (loading || !form) return <ContentLayout><Box textAlign="center" padding="xxl">Loading registration form…</Box></ContentLayout>;
  const primaryEmailKey = form.fields.find((field) => field.field_type === "email" && field.is_required)?.field_key
    || form.fields.find((field) => field.field_type === "email")?.field_key;
  return <ContentLayout header={<Header variant="h1" description={event?.name}>Registration form builder</Header>}>
    <SpaceBetween size="l">
      <EventFlowSteps activeStep={3} eventId={eventId} />
      <Container>
        <SpaceBetween size="s">
          <p>Choose the information attendees provide. Full name and a valid email stay required so organizers can identify participants and send confirmations.</p>
          <p>Form version {form.version_number} · {form.status === "current" ? "Published" : "Draft"}</p>
        </SpaceBetween>
      </Container>
      {form.fields.map((field, index) => {
        const isName = field.field_key === "full_name";
        const isEmail = field.field_key === primaryEmailKey;
        return <Container key={field.field_key} header={<Header variant="h2">{field.label || `Field ${index + 1}`}</Header>}>
          <div className="event-form-grid">
            <FormField label="Field label"><Input value={field.label} disabled={isName || isEmail} onChange={({ detail }) => changeField(index, "label", detail.value)} maxLength={150} /></FormField>
            <FormField label="Field type"><Select selectedOption={fieldTypes.find((type) => type.value === field.field_type)} options={fieldTypes} disabled={isName || isEmail} onChange={({ detail }) => {
              const type = detail.selectedOption.value;
              changeField(index, "field_type", type);
              if (["dropdown", "radio", "checkbox"].includes(type) && !field.options.length) changeField(index, "options", [{ label: "Option 1", value: "option_1" }]);
              if (!["dropdown", "radio", "checkbox"].includes(type)) changeField(index, "options", []);
            }} /></FormField>
            <FormField label="Placeholder"><Input value={field.placeholder || ""} onChange={({ detail }) => changeField(index, "placeholder", detail.value)} maxLength={200} /></FormField>
            <div className="event-form-wide">
              {fieldTypes.some((type) => type.value === field.field_type && ["dropdown", "radio", "checkbox"].includes(type.value)) && <FormField label="Options" description="Enter one option per line."><textarea className="native-event-input" rows={4} value={(field.options || []).map((option) => option.label).join("\n")} onChange={(event) => changeField(index, "options", optionList(event.target.value))} /></FormField>}
            </div>
            <label className="event-checkbox"><input type="checkbox" checked={field.is_required} disabled={isName || isEmail} onChange={(event) => changeField(index, "is_required", event.target.checked)} />Required</label>
          </div>
          <div className="form-builder-actions"><Button onClick={() => move(index, -1)} disabled={index === 0}>Move up</Button><Button onClick={() => move(index, 1)} disabled={index === form.fields.length - 1}>Move down</Button><Button onClick={() => setForm((current) => ({ ...current, fields: current.fields.filter((_, i) => i !== index) }))} disabled={isName || isEmail}>Remove field</Button></div>
        </Container>;
      })}
      <SpaceBetween direction="horizontal" size="s">
        <Button onClick={addField}>Add field</Button>
        <Button loading={saving} onClick={save}>Save draft</Button>
        <Button variant="primary" loading={saving} onClick={publish}>Publish form version</Button>
        <Button onClick={() => navigate(`/events/${eventId}/tickets`)}>Continue to ticket categories</Button>
      </SpaceBetween>
    </SpaceBetween>
  </ContentLayout>;
}
