import { useEffect, useMemo, useState } from "react";
import Box from "@cloudscape-design/components/box";
import Button from "@cloudscape-design/components/button";
import Container from "@cloudscape-design/components/container";
import ContentLayout from "@cloudscape-design/components/content-layout";
import ExpandableSection from "@cloudscape-design/components/expandable-section";
import FormField from "@cloudscape-design/components/form-field";
import Header from "@cloudscape-design/components/header";
import Input from "@cloudscape-design/components/input";
import Select from "@cloudscape-design/components/select";
import SpaceBetween from "@cloudscape-design/components/space-between";
import StatusIndicator from "@cloudscape-design/components/status-indicator";
import Table from "@cloudscape-design/components/table";
import { Link, useNavigate, useParams } from "react-router-dom";
import { cancelEvent, closeEventRegistrations, exportParticipants, loadEventManagement, loadParticipants, publishEvent, unpublishEvent } from "../api/eventsApi";
import EventFlowSteps from "../components/EventFlowSteps";

const allCategory = { label: "All ticket categories", value: "" };
const safeDate = (value) => value ? new Date(value).toLocaleString() : "";

export default function EventManagementPage() {
  const { eventId } = useParams(); const navigate = useNavigate();
  const [summary, setSummary] = useState(null); const [participants, setParticipants] = useState([]); const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [search, setSearch] = useState(""); const [category, setCategory] = useState(allCategory); const [dateFrom, setDateFrom] = useState(""); const [dateTo, setDateTo] = useState("");
  const [loading, setLoading] = useState(true); const [refreshKey, setRefreshKey] = useState(0); const [busy, setBusy] = useState(false); const [loadingMore, setLoadingMore] = useState(false);

  useEffect(() => {
    let live = true;
    loadEventManagement(eventId).then((data) => { if (live) setSummary(data); }).catch(() => {}).finally(() => { if (live) setLoading(false); });
    return () => { live = false; };
  }, [eventId, refreshKey]);

  async function filterParticipants(event) {
    event?.preventDefault();
    setBusy(true);
    try {
      const data = await loadParticipants(eventId, {
        search: search.trim(), ticket_category_id: category.value || undefined,
        date_from: dateFrom || undefined, date_to: dateTo || undefined, limit: 500,
      });
      setParticipants(data.participants); setTotal(data.total);
      setOffset(data.participants.length);
    } catch { /* Flashbar displays backend errors. */ }
    finally { setBusy(false); }
  }

  async function loadMore() {
    setLoadingMore(true);
    try {
      const data = await loadParticipants(eventId, {
        search: search.trim(), ticket_category_id: category.value || undefined,
        date_from: dateFrom || undefined, date_to: dateTo || undefined, limit: 500, offset,
      });
      setParticipants((current) => [...current, ...data.participants]); setOffset((current) => current + data.participants.length); setTotal(data.total);
    } catch { /* Flashbar displays backend errors. */ }
    finally { setLoadingMore(false); }
  }

  useEffect(() => {
    if (summary) filterParticipants();
    // Load the initial list and refresh it after event state changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [summary?.event_id, refreshKey]);

  const categoryOptions = useMemo(() => [allCategory, ...(summary?.categories || []).map((item) => ({ label: item.name, value: String(item.id) }))], [summary]);
  async function exportCsv() {
    try {
      const blob = await exportParticipants(eventId, { search: search.trim(), ticket_category_id: category.value || undefined, date_from: dateFrom || undefined, date_to: dateTo || undefined });
      const url = URL.createObjectURL(blob); const anchor = document.createElement("a");
      anchor.href = url; anchor.download = `event-${eventId}-participants.csv`; anchor.click(); window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch { /* Flashbar displays backend errors. */ }
  }
  async function runAction(action) {
    setBusy(true);
    try {
      await action(); setRefreshKey((value) => value + 1);
    } catch { /* Flashbar displays backend errors. */ }
    finally { setBusy(false); }
  }

  if (loading || !summary) return <ContentLayout><Box textAlign="center" padding="xxl">Loading event management…</Box></ContentLayout>;
  const columns = [
    { id: "name", header: "Participant", cell: (row) => <ExpandableSection headerText={row.participant_name || "Participant details"} variant="container"><SpaceBetween size="xs"><div>Email: {row.participant_email || "—"}</div><div>Phone: {row.participant_phone || "—"}</div><div>Registration: {row.registration_code}</div>{row.answers.map((answer) => <div key={answer.field_key}>{answer.label}: {Array.isArray(answer.value) ? answer.value.join(", ") : String(answer.value ?? "—")}</div>)}</SpaceBetween></ExpandableSection> },
    { id: "email", header: "Email", cell: (row) => row.participant_email || "—" },
    { id: "ticket", header: "Ticket", cell: (row) => row.ticket_category },
    { id: "created", header: "Registered", cell: (row) => safeDate(row.created_at) },
  ];
  const statusType = summary.status === "published" ? "success" : summary.status === "cancelled" ? "stopped" : summary.status === "closed" ? "warning" : "pending";

  return <ContentLayout header={<Header variant="h1" description={<StatusIndicator type={statusType}>{summary.status}</StatusIndicator>} actions={<SpaceBetween direction="horizontal" size="xs">{["published", "closed"].includes(summary.status) && <Button variant="primary" onClick={() => navigate(`/e/${summary.slug}`)}>View public page</Button>}<Button onClick={() => navigate(`/events/${eventId}/edit`)}>Edit event</Button><Button onClick={() => navigate(`/events/${eventId}/page`)}>Landing page</Button><Button onClick={() => navigate(`/events/${eventId}/form`)}>Registration form</Button><Button onClick={() => navigate(`/events/${eventId}/tickets`)}>Tickets</Button></SpaceBetween>}>{summary.event_name} management</Header>}>
    <SpaceBetween size="l">
      <div className="event-stat-grid">
        <Container><Box variant="awsui-key-label">Confirmed registrations</Box><Box variant="h1">{summary.total_registrations}</Box></Container>
        <Container><Box variant="awsui-key-label">Event capacity</Box><Box variant="h1">{summary.max_registrations ?? "Unlimited"}</Box></Container>
        <Container><Box variant="awsui-key-label">Event seats remaining</Box><Box variant="h1">{summary.seats_remaining ?? "—"}</Box></Container>
      </div>
      <EventFlowSteps activeStep={5} eventId={eventId} />
      {["published", "closed"].includes(summary.status) && <Container header={<Header variant="h2">Public event link</Header>}><Link to={`/e/${summary.slug}`}>{window.location.origin}/e/{summary.slug}</Link></Container>}
      <Container header={<Header variant="h2">Ticket category totals</Header>}>
        <Table items={summary.categories} columnDefinitions={[
          { id: "name", header: "Category", cell: (item) => item.name },
          { id: "registered", header: "Registered", cell: (item) => item.registered },
          { id: "capacity", header: "Capacity", cell: (item) => item.quantity },
          { id: "remaining", header: "Remaining", cell: (item) => item.seats_remaining },
          { id: "active", header: "Status", cell: (item) => item.is_active ? "Available" : "Inactive" },
        ]} />
      </Container>
      <Container header={<Header variant="h2" counter={`(${total})`} actions={<SpaceBetween direction="horizontal" size="xs"><Button onClick={() => filterParticipants()} loading={busy}>Apply filters</Button><Button onClick={exportCsv}>Export CSV</Button></SpaceBetween>}>Participants</Header>}>
        <form className="participant-filters" onSubmit={filterParticipants}>
          <FormField label="Search name, email or phone"><Input value={search} onChange={({ detail }) => setSearch(detail.value)} /></FormField>
          <FormField label="Ticket category"><Select selectedOption={category} options={categoryOptions} onChange={({ detail }) => setCategory(detail.selectedOption)} /></FormField>
          <FormField label="From"><input className="native-event-input" type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} /></FormField>
          <FormField label="To"><input className="native-event-input" type="date" min={dateFrom || undefined} value={dateTo} onChange={(e) => setDateTo(e.target.value)} /></FormField>
        </form>
        <Table items={participants} columnDefinitions={columns} loading={busy} loadingText="Loading participants" empty={<Box textAlign="center" color="text-body-secondary">No participants match these filters.</Box>} />
        {participants.length < total && <div className="form-builder-actions"><Button loading={loadingMore} onClick={loadMore}>Load more participants ({participants.length} of {total})</Button></div>}
      </Container>
      <Container header={<Header variant="h2">Event actions</Header>}>
        <SpaceBetween direction="horizontal" size="s">
          {(summary.status === "draft" || summary.status === "closed") && <Button loading={busy} variant="primary" onClick={() => runAction(() => publishEvent(eventId))}>{summary.status === "closed" ? "Reopen registrations" : "Publish event"}</Button>}
          {summary.status === "published" && <Button loading={busy} onClick={() => runAction(() => closeEventRegistrations(eventId))}>Close registrations</Button>}
          {(summary.status === "published" || summary.status === "closed") && <Button loading={busy} onClick={() => runAction(() => unpublishEvent(eventId))}>Unpublish event</Button>}
          {summary.status !== "cancelled" && <Button loading={busy} onClick={() => { if (window.confirm("Cancel this event? Existing registrations will be retained.")) runAction(() => cancelEvent(eventId)); }}>Cancel event</Button>}
        </SpaceBetween>
      </Container>
    </SpaceBetween>
  </ContentLayout>;
}
