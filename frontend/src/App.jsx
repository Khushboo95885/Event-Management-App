import { useEffect } from "react";
import { useDispatch, useSelector } from "react-redux";
import { Navigate, Route, Routes } from "react-router-dom";
import LoadingScreen from "./components/LoadingScreen";
import DashboardPage from "./pages/DashboardPage";
import LoginPage from "./pages/LoginPage";
import RegisterPage from "./pages/RegisterPage";
import { fetchMeRequest } from "./store/auth/authSlice";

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
      <Route
        path="/dashboard"
        element={
          <RequireAuth>
            <DashboardPage />
          </RequireAuth>
        }
      />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
