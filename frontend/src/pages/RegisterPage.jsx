import { useState } from "react";
import { useDispatch, useSelector } from "react-redux";
import { useNavigate } from "react-router-dom";
import Button from "@cloudscape-design/components/button";
import Container from "@cloudscape-design/components/container";
import FileUpload from "@cloudscape-design/components/file-upload";
import Form from "@cloudscape-design/components/form";
import FormField from "@cloudscape-design/components/form-field";
import Header from "@cloudscape-design/components/header";
import Input from "@cloudscape-design/components/input";
import Link from "@cloudscape-design/components/link";
import SpaceBetween from "@cloudscape-design/components/space-between";
import Textarea from "@cloudscape-design/components/textarea";
import { registerRequest } from "../store/auth/authSlice";

const fileUploadText = {
  uploadButtonText: (multiple) => (multiple ? "Choose files" : "Choose file"),
  dropzoneText: (multiple) => (multiple ? "Drop files to upload" : "Drop file to upload"),
  removeFileAriaLabel: (index) => `Remove file ${index + 1}`,
  limitShowFewer: "Show fewer files",
  limitShowMore: "Show more files",
  errorIconAriaLabel: "Error",
};

function fieldErrorsFor(values) {
  const errors = {};
  if (values.name.trim().length < 2) errors.name = "Enter the organization name.";
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(values.email.trim())) errors.email = "Enter a valid email.";
  if (!/^\+?[0-9]{7,15}$/.test(values.phone.replace(/[\s-]/g, ""))) {
    errors.phone = "Enter a phone number with 7 to 15 digits.";
  }
  if (values.password.length < 8) errors.password = "Use at least 8 characters.";
  if (values.password.length > 72) errors.password = "Use 72 characters or fewer.";
  if (values.description.length > 1000) errors.description = "Keep the description under 1000 characters.";
  if (values.logo && values.logo.size > 2 * 1024 * 1024) errors.logo = "Logo must be 2 MB or smaller.";
  return errors;
}

export default function RegisterPage() {
  const navigate = useNavigate();
  const dispatch = useDispatch();
  const submitting = useSelector((state) => state.auth.submitting);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [description, setDescription] = useState("");
  const [files, setFiles] = useState([]);
  const [fieldErrors, setFieldErrors] = useState({});

  function handleSubmit() {
    const logo = files[0];
    const errors = fieldErrorsFor({ name, email, phone, password, description, logo });
    setFieldErrors(errors);
    if (Object.keys(errors).length > 0) return;

    dispatch(
      registerRequest({
        name: name.trim(),
        email: email.trim(),
        phone: phone.replace(/[\s-]/g, ""),
        password,
        description: description.trim(),
        logo,
      }),
    );
  }

  return (
    <div className="auth-page">
      <Container
        header={
          <Header variant="h1" description="This account is for your organization, not a single attendee.">
            Create an organization
          </Header>
        }
      >
        <Form
          actions={
            <SpaceBetween direction="horizontal" size="xs">
              <Button formAction="none" onClick={() => navigate("/login")}>
                Cancel
              </Button>
              <Button variant="primary" loading={submitting} onClick={handleSubmit}>
                Create account
              </Button>
            </SpaceBetween>
          }
        >
          <SpaceBetween size="l">
            <FormField label="Organization name" errorText={fieldErrors.name}>
              <Input value={name} onChange={({ detail }) => setName(detail.value)} />
            </FormField>
            <FormField label="Email" errorText={fieldErrors.email}>
              <Input
                value={email}
                type="email"
                autoComplete="email"
                onChange={({ detail }) => setEmail(detail.value)}
              />
            </FormField>
            <FormField label="Phone" errorText={fieldErrors.phone} constraintText="Digits only, with an optional leading +.">
              <Input
                value={phone}
                type="tel"
                autoComplete="tel"
                onChange={({ detail }) => setPhone(detail.value)}
              />
            </FormField>
            <FormField label="Password" errorText={fieldErrors.password} constraintText="At least 8 characters.">
              <Input
                value={password}
                type="password"
                autoComplete="new-password"
                onChange={({ detail }) => setPassword(detail.value)}
              />
            </FormField>
            <FormField label="Description" errorText={fieldErrors.description}>
              <Textarea value={description} onChange={({ detail }) => setDescription(detail.value)} />
            </FormField>
            <FormField label="Logo" errorText={fieldErrors.logo} constraintText="PNG, JPG, or WebP. Max 2 MB. Optional.">
              <FileUpload
                value={files}
                onChange={({ detail }) => setFiles(detail.value)}
                accept="image/png,image/jpeg,image/webp"
                i18nStrings={fileUploadText}
              />
            </FormField>
            <Link
              href="/login"
              onFollow={(event) => {
                event.preventDefault();
                navigate("/login");
              }}
            >
              Already have an account? Sign in
            </Link>
          </SpaceBetween>
        </Form>
      </Container>
    </div>
  );
}
