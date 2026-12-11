import { useEffect, useState } from "react";
import { useDispatch, useSelector } from "react-redux";
import Box from "@cloudscape-design/components/box";
import Button from "@cloudscape-design/components/button";
import Container from "@cloudscape-design/components/container";
import ContentLayout from "@cloudscape-design/components/content-layout";
import Header from "@cloudscape-design/components/header";
import SpaceBetween from "@cloudscape-design/components/space-between";
import Spinner from "@cloudscape-design/components/spinner";
import StatusIndicator from "@cloudscape-design/components/status-indicator";
import Table from "@cloudscape-design/components/table";
import { useNavigate } from "react-router-dom";
import { loadDashboard } from "../api/eventsApi";

const emptyDashboard = {
  stats: { total_events: 0, active_events: 0, total_registrations: 0 },
  upcoming_events: [],
  past_events: [],
  recent_registrations: [],
};

function eventWhen(event) {
  return `${event.event_date} · ${event.start_time} (${event.event_timezone})`;
}

function eventStatus(event) {
  if (event.status === "published") return <StatusIndicator type="success">Published</StatusIndicator>;
  if (event.status === "cancelled") return <StatusIndicator type="stopped">Cancelled</StatusIndicator>;
  if (event.status === "closed") return <StatusIndicator type="warning">Registrations closed</StatusIndicator>;
  return <StatusIndicator type="pending">Draft</StatusIndicator>;
}

export default function DashboardPage() {
  const navigate = useNavigate();
  const organization = useSelector((state) => state.auth.organization);
  const [dashboard, setDashboard] = useState(emptyDashboard);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    loadDashboard()
      .then((data) => {
        if (active) setDashboard(data);
      })
      .catch(() => {})
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, []);

  const eventColumns = [
    { id: "name", header: "Event", cell: (item) => item.name },
    { id: "when", header: "Date and time", cell: eventWhen },
    { id: "status", header: "Status", cell: eventStatus },
    { id: "registrations", header: "Registrations", cell: (item) => item.registration_count },
    {
      id: "actions",
      header: "Actions",
      cell: (item) => (
        <SpaceBetween direction="horizontal" size="xs">
          <Button variant="link" onClick={() => navigate(`/events/${item.id}/edit`)}>Edit</Button>
          <Button variant="link" onClick={() => navigate(`/events/${item.id}/page`)}>Build page</Button>
          <Button variant="link" onClick={() => navigate(`/events/${item.id}/manage`)}>Manage</Button>
        </SpaceBetween>
      ),
    },
  ];

  return (
      <ContentLayout
        header={
          <Header
            variant="h1"
            description="Your events, registrations, and next steps in one place."
            actions={<Button variant="primary" onClick={() => navigate("/events/new")}>Create event</Button>}
          >
            Welcome, {organization.name}
          </Header>
        }
      >
        <SpaceBetween size="l">
          {loading ? (
            <Box textAlign="center" padding="xxl"><Spinner size="large" /></Box>
          ) : (
            <>
              <div className="event-stat-grid">
                <Container><Box variant="awsui-key-label">Total events</Box><Box variant="h1">{dashboard.stats.total_events}</Box></Container>
                <Container><Box variant="awsui-key-label">Active events</Box><Box variant="h1">{dashboard.stats.active_events}</Box></Container>
                <Container><Box variant="awsui-key-label">Registrations</Box><Box variant="h1">{dashboard.stats.total_registrations}</Box></Container>
              </div>
              <div className="dashboard-upcoming-card">
                <Container
                  header={<Header variant="h2" counter={`(${dashboard.upcoming_events.length})`}>Upcoming events</Header>}
                >
                  <div className="dashboard-table-wrap">
                    <Table
                      variant="embedded"
                      wrapLines
                      items={dashboard.upcoming_events}
                      columnDefinitions={eventColumns}
                      empty={<Box textAlign="center" color="text-body-secondary">No upcoming events yet. Create one to get started.</Box>}
                      header={<Header actions={<Button onClick={() => navigate("/events/new")}>Create event</Button>}>Your schedule</Header>}
                    />
                  </div>
                </Container>
              </div>
              <div className="event-dashboard-columns">
                <Container header={<Header variant="h2">Recent registrations</Header>}>
                  <div className="dashboard-table-wrap">
                  <Table
                    variant="embedded"
                    wrapLines
                    items={dashboard.recent_registrations}
                    columnDefinitions={[
                      { id: "person", header: "Participant", cell: (row) => row.participant_name || row.participant_email, width: "38%" },
                      { id: "event", header: "Event", cell: (row) => row.event_name, width: "34%" },
                      { id: "code", header: "Code", cell: (row) => row.registration_code, width: "28%" },
                    ]}
                    empty={<Box textAlign="center" color="text-body-secondary">No registrations yet.</Box>}
                  />
                  </div>
                </Container>
                <Container header={<Header variant="h2">Past events</Header>}>
                  <div className="dashboard-table-wrap">
                  <Table
                    variant="embedded"
                    wrapLines
                    items={dashboard.past_events}
                    columnDefinitions={[
                      { id: "name", header: "Event", cell: (item) => item.name, width: "22%" },
                      { id: "when", header: "Date", cell: eventWhen, width: "34%" },
                      { id: "count", header: "Registrations", cell: (item) => item.registration_count, width: "18%" },
                      { id: "actions", header: "Actions", cell: (item) => <span className="dashboard-actions"><Button variant="link" onClick={() => navigate(`/events/${item.id}/edit`)}>Edit</Button><Button variant="link" onClick={() => navigate(`/events/${item.id}/manage`)}>Manage</Button></span>, width: "26%" },
                    ]}
                    empty={<Box textAlign="center" color="text-body-secondary">Past events will appear here.</Box>}
                  />
                  </div>
                </Container>
              </div>
            </>
          )}
        </SpaceBetween>
      </ContentLayout>
  );
}
