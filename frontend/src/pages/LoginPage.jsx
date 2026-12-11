import { useState } from "react";
import { useDispatch, useSelector } from "react-redux";
import { useNavigate } from "react-router-dom";
import Button from "@cloudscape-design/components/button";
import Container from "@cloudscape-design/components/container";
import Form from "@cloudscape-design/components/form";
import FormField from "@cloudscape-design/components/form-field";
import Header from "@cloudscape-design/components/header";
import Input from "@cloudscape-design/components/input";
import Link from "@cloudscape-design/components/link";
import SpaceBetween from "@cloudscape-design/components/space-between";
import { loginRequest } from "../store/auth/authSlice";
import eventFlowMark from "../assets/eventflow-mark.svg";

export default function LoginPage() {
  const navigate = useNavigate();
  const dispatch = useDispatch();
  const submitting = useSelector((state) => state.auth.submitting);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  function handleSubmit() {
    if (!email.trim() || !password) {
      setError("Enter your email and password.");
      return;
    }
    setError("");
    dispatch(loginRequest({ email: email.trim(), password }));
  }

  return (
    <div className="auth-page auth-login-page">
      <img className="auth-watermark" src={eventFlowMark} alt="" aria-hidden="true" />
      <div className="auth-brand"><img src={eventFlowMark} alt="" /><span>EventFlow</span></div>
      <div className="auth-login-card"><Container header={<Header variant="h1">Sign in</Header>}>
        <Form
          actions={
            <SpaceBetween direction="horizontal" size="xs">
              <Button variant="primary" loading={submitting} onClick={handleSubmit}>
                Sign in
              </Button>
            </SpaceBetween>
          }
        >
          <SpaceBetween size="l">
            <FormField label="Email" errorText={error && !email.trim() ? error : undefined}>
              <Input
                value={email}
                type="email"
                autoComplete="username"
                onChange={({ detail }) => setEmail(detail.value)}
                onKeyDown={({ detail }) => {
                  if (detail.key === "Enter") handleSubmit();
                }}
              />
            </FormField>
            <FormField label="Password" errorText={error && !password ? error : undefined}>
              <Input
                value={password}
                type="password"
                autoComplete="current-password"
                onChange={({ detail }) => setPassword(detail.value)}
                onKeyDown={({ detail }) => {
                  if (detail.key === "Enter") handleSubmit();
                }}
              />
            </FormField>
            <Link
              href="/register"
              onFollow={(event) => {
                event.preventDefault();
                navigate("/register");
              }}
            >
              Create an organization
            </Link>
          </SpaceBetween>
        </Form>
      </Container></div>
    </div>
  );
}
