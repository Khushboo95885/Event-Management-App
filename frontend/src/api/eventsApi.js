import { del, get, post, put } from "./http";

let dashboardRequest = null;
export function loadDashboard() {
  if (!dashboardRequest) {
    dashboardRequest = get("/api/dashboard")
      .then((response) => response.data)
      .finally(() => { dashboardRequest = null; });
  }
  return dashboardRequest;
}

export function loadEvents() {
  return get("/api/events").then((response) => response.data);
}

export function loadEvent(eventId) {
  return get(`/api/events/${eventId}`).then((response) => response.data);
}

export function createEvent(payload) {
  return post("/api/events", payload).then((response) => response.data);
}

export function updateEvent(eventId, payload) {
  return put(`/api/events/${eventId}`, payload).then((response) => response.data);
}

export function publishEvent(eventId) {
  return post(`/api/events/${eventId}/publish`, {}).then((response) => response.data);
}

export function loadPublicEvent(slug) {
  return get(`/api/public/events/${slug}`).then((response) => response.data);
}

export function uploadEventMedia(eventId, placement, file) {
  const body = new FormData();
  body.append("placement", placement);
  body.append("file", file);
  return post(`/api/events/${eventId}/media`, body).then((response) => response.data);
}

export function deleteGalleryImage(eventId, imageId) {
  return del(`/api/events/${eventId}/media/${imageId}`).then((response) => response.data);
}

export function uploadPageMedia(eventId, file) {
  const body = new FormData();
  body.append("file", file);
  return post(`/api/events/${eventId}/page-media`, body).then((response) => response.data);
}

export function loadLandingPage(eventId) {
  return get(`/api/events/${eventId}/landing-page`).then((response) => response.data);
}

export function saveLandingPage(eventId, payload) {
  return put(`/api/events/${eventId}/landing-page`, payload).then((response) => response.data);
}

export function loadRegistrationForm(eventId) {
  return get(`/api/events/${eventId}/registration-form`).then((response) => response.data);
}

export function saveRegistrationForm(eventId, payload) {
  return put(`/api/events/${eventId}/registration-form`, payload).then((response) => response.data);
}

export function publishRegistrationForm(eventId) {
  return post(`/api/events/${eventId}/registration-form/publish`, {}).then((response) => response.data);
}

export function loadTicketCategories(eventId) {
  return get(`/api/events/${eventId}/ticket-categories`).then((response) => response.data);
}

export function saveTicketCategories(eventId, categories) {
  return put(`/api/events/${eventId}/ticket-categories`, { categories }).then((response) => response.data);
}

export function saveRegistrationSettings(eventId, settings) {
  return put(`/api/events/${eventId}/registration-settings`, settings).then((response) => response.data);
}

export function loadEventManagement(eventId) {
  return get(`/api/events/${eventId}/management`).then((response) => response.data);
}

export function loadParticipants(eventId, params = {}) {
  return get(`/api/events/${eventId}/participants`, { params }).then((response) => response.data);
}

export function exportParticipants(eventId, params = {}) {
  return get(`/api/events/${eventId}/participants.csv`, { params, responseType: "blob" }).then((response) => response.data);
}

export function submitPublicRegistration(slug, payload, idempotencyKey) {
  return post(`/api/public/events/${slug}/registrations`, payload, {
    headers: { "Idempotency-Key": idempotencyKey },
  }).then((response) => response.data);
}

export function unpublishEvent(eventId) {
  return post(`/api/events/${eventId}/unpublish`, {}).then((response) => response.data);
}

export function closeEventRegistrations(eventId) {
  return post(`/api/events/${eventId}/close-registrations`, {}).then((response) => response.data);
}

export function cancelEvent(eventId) {
  return del(`/api/events/${eventId}`).then((response) => response.data);
}
