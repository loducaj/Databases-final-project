// Every page talks to the back end through this file.

// ---- Your login ----
// Sign-up and login answer with a token. The browser keeps it (and who you are) in localStorage and
// sends it with every call as "Authorization: Bearer <token>". Logging out just forgets them.

const TOKEN = "jobtrail.token";
const USER = "jobtrail.user";

// The logged-in user, { user_id, name, email }, or null when logged out.
export function currentUser() {
  const user = localStorage.getItem(USER);
  return localStorage.getItem(TOKEN) && user ? JSON.parse(user) : null;
}

export function logOut() {
  localStorage.removeItem(TOKEN);
  localStorage.removeItem(USER);
}

function remember({ token, user }) {
  localStorage.setItem(TOKEN, token);
  localStorage.setItem(USER, JSON.stringify(user));
  return user;
}

export async function logIn(email, password) {
  logOut(); // so an old token isn't sent along
  return remember(await send("POST", "/login", { email, password }));
}

export async function signUp(name, email, password) {
  logOut();
  return remember(await send("POST", "/signup", { name, email, password }));
}

// ---- Real calls to FastAPI. Vite forwards /api to port 8000 (see vite.config.js). ----

async function request(path, options = {}) {
  const token = localStorage.getItem(TOKEN);
  const headers = token ? { ...options.headers, Authorization: `Bearer ${token}` } : options.headers;
  const response = await fetch(`/api${path}`, { ...options, headers });
  const body = await response.json().catch(() => null); // a 204 (deleted) has no body
  if (response.status === 401 && token) {
    // The API stopped accepting the token (logins last 8 hours): forget it and go log in again.
    logOut();
    window.location.assign("/login?expired=1");
  }
  if (!response.ok) {
    throw new Error(errorMessage(body, response.status));
  }
  return body;
}

// FastAPI puts the reason in "detail": a sentence for the API's own errors (403, 404, 409),
// or a list of problems when the input fails validation (422), e.g. a title that's too long.
function errorMessage(body, status) {
  const detail = body?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map(plainProblem).join(" ");
  return `Request failed (${status})`;
}

// What each field is called on the pages.
const FIELD_NAMES = {
  name: "Name", email: "Email", password: "Password", company: "Company", industry: "Industry",
  title: "Job title", location: "Location", url: "Posting link", applied_on: "Applied on",
};

// FastAPI words a 422 problem for programmers ("String should have at least 1 character"),
// so turn it into a sentence about the field, e.g. "Company can't be blank."
function plainProblem({ type, loc, msg, ctx }) {
  const field = FIELD_NAMES[loc.at(-1)] ?? loc.at(-1);
  if (type === "string_too_short") {
    return ctx.min_length === 1 ? `${field} can't be blank.` : `${field} needs at least ${ctx.min_length} characters.`;
  }
  if (type === "string_too_long") return `${field} can be at most ${ctx.max_length} characters.`;
  if (type === "string_pattern_mismatch" && field === "Posting link") return "Posting link has to start with http:// or https://.";
  if (type === "string_pattern_mismatch" && field === "Email") return "Email has to look like name@school.edu.";
  if (type === "value_error") return `${field} ${msg.replace("Value error, ", "")}.`; // the API's own checks
  return `${field}: ${msg}`;
}

function send(method, path, data) {
  return request(path, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
}

// Applications (only ever your own)

export function getApplications() {
  return request("/applications");
}

// application = { applied_on, applied_via } plus posting_id (a posting in the list) or posting (a new one).
// A new company, the posting and the application are saved in one transaction.
export function logApplication(application) {
  return send("POST", "/applications", application);
}

export function updateStatus(applicationId, status) {
  return send("PATCH", `/applications/${applicationId}/status`, { status });
}

export function deleteApplication(applicationId) {
  return request(`/applications/${applicationId}`, { method: "DELETE" });
}

// Postings (shared by everyone; only the person who added one can edit or delete it)

export function getPostings() {
  return request("/postings");
}

export function addPosting(fields) {
  return send("POST", "/postings", fields);
}

export function updatePosting(postingId, fields) {
  return send("PUT", `/postings/${postingId}`, fields);
}

export function deletePosting(postingId) {
  return request(`/postings/${postingId}`, { method: "DELETE" });
}

// Dashboard: the 6 queries in database/queries.sql, run for you.
// Returns { responseRate, daysToReply, ghosted, reposts, weekly, companyRank }, one list of rows each.
export function getDashboardStats() {
  return request("/stats");
}
