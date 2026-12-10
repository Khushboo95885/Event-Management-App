import { get, post } from "./http";

export function login(body) {
  return post("/api/auth/login", body).then((response) => response.data);
}

export function register(fields) {
  const body = new FormData();
  body.append("name", fields.name);
  body.append("email", fields.email);
  body.append("phone", fields.phone);
  body.append("password", fields.password);
  body.append("description", fields.description);
  if (fields.logo) body.append("logo", fields.logo);
  return post("/api/auth/register", body).then((response) => response.data);
}

export function logout() {
  return post("/api/auth/logout").then((response) => response.data);
}

let currentOrganizationRequest = null;
export function currentOrganization() {
  if (!currentOrganizationRequest) {
    currentOrganizationRequest = get("/api/auth/me", { skipErrorFlash: true })
      .then((response) => response.data)
      .finally(() => { currentOrganizationRequest = null; });
  }
  return currentOrganizationRequest;
}
