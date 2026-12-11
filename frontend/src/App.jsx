import { useEffect } from "react";
import { useDispatch, useSelector } from "react-redux";
import { Navigate, Outlet, Route, Routes } from "react-router-dom";
import LoadingScreen from "./components/LoadingScreen";
import DashboardPage from "./pages/DashboardPage";
import EventFormPage from "./pages/EventFormPage";
import LandingPageBuilderPage from "./pages/LandingPageBuilderPage";
import EventPreviewPage from "./pages/EventPreviewPage";
import RegistrationFormBuilderPage from "./pages/RegistrationFormBuilderPage";
import TicketCategoriesPage from "./pages/TicketCategoriesPage";
import EventManagementPage from "./pages/EventManagementPage";
import PublicEventPage from "./pages/PublicEventPage";
import LoginPage from "./pages/LoginPage";
import RegisterPage from "./pages/RegisterPage";
import { fetchMeRequest } from "./store/auth/authSlice";
import OrganizationShell from "./components/OrganizationShell";

function Home() {
  const { organization, status } = useSelector((state) => state.auth);
  if (status === "loading") return <LoadingScreen />;
  return <Navigate to={organization ? "/dashboard" : "/login"} replace />;
}

function RequireAuth({ children }) {
  const { organization, status } = useSelector((state) => state.auth);
  if (status === "loading") return <LoadingScreen />;
  if (!organization) return <Navigate to="/login" replace />;
  return children;
}

function AuthenticatedLayout() {
  return <RequireAuth><OrganizationShell><Outlet /></OrganizationShell></RequireAuth>;
}

function GuestOnly({ children }) {
  const { organization, status } = useSelector((state) => state.auth);
  if (status === "loading") return <LoadingScreen />;
  if (organization) return <Navigate to="/dashboard" replace />;
  return children;
}

export default function App() {
  const dispatch = useDispatch();

  useEffect(() => {
    dispatch(fetchMeRequest());
  }, [dispatch]);

  return (
    <Routes>
      <Route path="/" element={<Home />} />
      <Route
        path="/login"
        element={
          <GuestOnly>
            <LoginPage />
          </GuestOnly>
        }
      />
      <Route
        path="/register"
        element={
          <GuestOnly>
            <RegisterPage />
          </GuestOnly>
        }
      />
      <Route element={<AuthenticatedLayout />}>
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/events/new" element={<EventFormPage />} />
        <Route path="/events/:eventId/edit" element={<EventFormPage />} />
        <Route path="/events/:eventId/page" element={<LandingPageBuilderPage />} />
        <Route path="/events/:eventId/page/preview" element={<EventPreviewPage />} />
        <Route path="/events/:eventId/form" element={<RegistrationFormBuilderPage />} />
        <Route path="/events/:eventId/tickets" element={<TicketCategoriesPage />} />
        <Route path="/events/:eventId/manage" element={<EventManagementPage />} />
      </Route>
      <Route path="/e/:slug" element={<PublicEventPage />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
