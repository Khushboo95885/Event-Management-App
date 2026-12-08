import { useDispatch, useSelector } from "react-redux";
import Box from "@cloudscape-design/components/box";
import Container from "@cloudscape-design/components/container";
import ContentLayout from "@cloudscape-design/components/content-layout";
import Header from "@cloudscape-design/components/header";
import KeyValuePairs from "@cloudscape-design/components/key-value-pairs";
import SpaceBetween from "@cloudscape-design/components/space-between";
import TopNavigation from "@cloudscape-design/components/top-navigation";
import { logoutRequest } from "../store/auth/authSlice";

export default function DashboardPage() {
  const dispatch = useDispatch();
  const organization = useSelector((state) => state.auth.organization);

  return (
    <>
      <TopNavigation
        identity={{ href: "/dashboard", title: "Event Management" }}
        utilities={[
          { type: "button", text: organization.name },
          { type: "button", text: "Sign out", onClick: () => dispatch(logoutRequest()) },
        ]}
      />
      <ContentLayout
        header={
          <Header variant="h1" description={organization.email}>
            {organization.name}
          </Header>
        }
      >
        <SpaceBetween size="l">
          <Container header={<Header variant="h2">Organization profile</Header>}>
            <SpaceBetween size="m">
              {organization.logo_url && (
                <img className="org-logo" src={organization.logo_url} alt={`${organization.name} logo`} />
              )}
              <KeyValuePairs
                columns={2}
                items={[
                  { label: "Email", value: organization.email },
                  { label: "Phone", value: organization.phone },
                  { label: "Description", value: organization.description || "No description yet." },
                ]}
              />
            </SpaceBetween>
          </Container>
          <Box variant="p" color="text-body-secondary">
            Events and registrations will be managed from this dashboard next.
          </Box>
        </SpaceBetween>
      </ContentLayout>
    </>
  );
}
