import AppLayout from "@cloudscape-design/components/app-layout";
import BreadcrumbGroup from "@cloudscape-design/components/breadcrumb-group";
import SideNavigation from "@cloudscape-design/components/side-navigation";
import TopNavigation from "@cloudscape-design/components/top-navigation";
import { useLocation, useNavigate } from "react-router-dom";
import { useState } from "react";
import { useDispatch, useSelector } from "react-redux";
import { logoutRequest } from "../store/auth/authSlice";
import eventFlowMark from "../assets/eventflow-mark.svg";

const navigationItems = [
  { type: "section", text: "Workspace", items: [
    { type: "link", text: "Overview", href: "/dashboard" },
    { type: "link", text: "Create event", href: "/events/new" },
  ] },
];

export default function OrganizationShell({ children }) {
  const navigate = useNavigate();
  const location = useLocation();
  const dispatch = useDispatch();
  const organization = useSelector((state) => state.auth.organization);
  const [navigationOpen, setNavigationOpen] = useState(true);
  const path = location.pathname;
  const activeHref = path === "/events/new" || /\/events\/[^/]+\/edit$/.test(path) ? "/events/new" : "/dashboard";
  const breadcrumbItems = path === "/dashboard"
    ? [{ text: "Home", href: "/dashboard" }, { text: "Overview", href: "/dashboard" }]
    : path === "/events/new"
      ? [{ text: "Home", href: "/dashboard" }, { text: "Events", href: "/dashboard" }, { text: "Create event", href: "/events/new" }]
      : /\/edit$/.test(path)
        ? [{ text: "Home", href: "/dashboard" }, { text: "Events", href: "/dashboard" }, { text: "Edit event", href: path }]
        : /\/page\/preview$/.test(path)
          ? [{ text: "Home", href: "/dashboard" }, { text: "Events", href: "/dashboard" }, { text: "Preview", href: path }]
          : /\/page$/.test(path)
            ? [{ text: "Home", href: "/dashboard" }, { text: "Events", href: "/dashboard" }, { text: "Landing page", href: path }]
          : /\/form$/.test(path)
            ? [{ text: "Home", href: "/dashboard" }, { text: "Events", href: "/dashboard" }, { text: "Registration form", href: path }]
            : /\/tickets$/.test(path)
              ? [{ text: "Home", href: "/dashboard" }, { text: "Events", href: "/dashboard" }, { text: "Ticket categories", href: path }]
              : /\/manage$/.test(path)
                ? [{ text: "Home", href: "/dashboard" }, { text: "Events", href: "/dashboard" }, { text: "Manage event", href: path }]
            : [{ text: "Home", href: "/dashboard" }];
  const followNavigation = (event) => {
    event.preventDefault();
    if (event.detail.href) navigate(event.detail.href);
  };
  return <>
    <TopNavigation className="eventflow-top-navigation" identity={{ href: "/dashboard", title: "EventFlow", logo: { src: eventFlowMark, alt: "EventFlow" }, onFollow: followNavigation }} visualContext="top-navigation" utilities={[
      { type: "button", text: organization?.name || "Organization" },
      { type: "button", text: "Sign out", onClick: () => dispatch(logoutRequest()) },
    ]} />
    <AppLayout
      content={children}
      navigation={<SideNavigation header={{ text: "Event Management", href: "/dashboard" }} items={navigationItems} activeHref={activeHref} onFollow={followNavigation} />}
      navigationOpen={navigationOpen}
      onNavigationChange={({ detail }) => setNavigationOpen(detail.open)}
      navigationWidth={240}
      maxContentWidth={1440}
      toolsHide
      breadcrumbs={<BreadcrumbGroup items={breadcrumbItems} onFollow={followNavigation} />}
      ariaLabels={{ navigation: "Main navigation", navigationToggle: "Open navigation", navigationClose: "Close navigation" }}
    />
  </>;
}
