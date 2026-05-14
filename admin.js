// =====================================================================
// admin.js — EventZone Admin Dashboard Logic
// =====================================================================

const ADMIN_API = "http://127.0.0.1:5000";

// ── Role guard ────────────────────────────────────────────────────────────

(function guardAdmin() {
  const token = localStorage.getItem("jwt");
  if (!token) { window.location.href = "/"; return; }

  try {
    const base64  = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    const payload = JSON.parse(atob(base64));
    if (payload.role !== "admin") { window.location.href = "/"; return; }
    if (payload.exp && payload.exp < Date.now() / 1000) {
      localStorage.removeItem("jwt");
      window.location.href = "/";
    }
  } catch {
    window.location.href = "/";
  }
})();

// ── Shared fetch wrapper ──────────────────────────────────────────────────

async function adminFetch(url, options = {}) {
  const token = localStorage.getItem("jwt");
  options.headers = {
    "Content-Type": "application/json",
    "Authorization": `Bearer ${token}`,
    ...(options.headers || {}),
  };
  const res  = await fetch(ADMIN_API + url, options);
  const json = await res.json();
  if (!json.success) throw new Error(json.message || "Request failed");
  return json.data;
}

// ── Nav ───────────────────────────────────────────────────────────────────

function initAdminNav() {
  const token   = localStorage.getItem("jwt");
  const payload = JSON.parse(atob(token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")));
  const actions = document.getElementById("adminActions");
  if (actions) {
    actions.innerHTML = `
      <span style="font-weight:600;margin-right:12px;color:#e2e2f0;">Admin: ${payload.full_name}</span>
      <button class="btn outline" onclick="adminLogout()">Logout</button>
    `;
  }
}

function adminLogout() {
  localStorage.removeItem("jwt");
  window.location.href = "/";
}

// ── Stats ─────────────────────────────────────────────────────────────────

async function loadStats() {
  try {
    const data = await adminFetch("/api/admin/stats");
    document.getElementById("statBookings").textContent = data.total_bookings;
    document.getElementById("statRevenue").textContent  = `ZMW ${data.total_revenue.toFixed(2)}`;
    document.getElementById("statEvents").textContent   = data.active_events;
    document.getElementById("statUsers").textContent    = data.registered_users;
  } catch (err) {
    console.error("Stats error:", err.message);
  }
}

// ── Bookings ──────────────────────────────────────────────────────────────

let currentPage   = 1;
let currentStatus = "all";

async function loadBookings(page = 1, statusFilter = "all") {
  currentPage   = page;
  currentStatus = statusFilter;

  const tbody = document.getElementById("bookingsBody");
  tbody.innerHTML = `<tr><td colspan="7" class="loading-cell">Loading…</td></tr>`;

  try {
    const data = await adminFetch(
      `/api/admin/bookings?page=${page}&status=${statusFilter}`
    );

    if (!data.bookings || data.bookings.length === 0) {
      tbody.innerHTML = `<tr><td colspan="7" class="loading-cell">No bookings found.</td></tr>`;
      document.getElementById("bookingsPagination").innerHTML = "";
      return;
    }

    tbody.innerHTML = data.bookings.map(b => `
      <tr>
        <td>${b.id}</td>
        <td>${b.guest_name || "—"}</td>
        <td>${b.event_title || "—"}</td>
        <td>${b.event_date || "—"}</td>
        <td>${b.ticket_quantity || "—"}</td>
        <td>ZMW ${(b.total_price || 0).toFixed(2)}</td>
        <td><span class="badge badge-${b.status}">${b.status}</span></td>
      </tr>
    `).join("");

    renderPagination(data.page, data.total_pages);
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="7" class="loading-cell" style="color:#f87171;">${err.message}</td></tr>`;
  }
}

function renderPagination(page, totalPages) {
  const el = document.getElementById("bookingsPagination");
  if (!el) return;
  el.innerHTML = `
    <button onclick="loadBookings(${page - 1}, '${currentStatus}')"
      ${page <= 1 ? "disabled" : ""}>← Prev</button>
    <span class="page-info">Page ${page} of ${totalPages}</span>
    <button onclick="loadBookings(${page + 1}, '${currentStatus}')"
      ${page >= totalPages ? "disabled" : ""}>Next →</button>
  `;
}

// ── Users ─────────────────────────────────────────────────────────────────

async function loadUsers() {
  const tbody = document.getElementById("usersBody");
  tbody.innerHTML = `<tr><td colspan="6" class="loading-cell">Loading…</td></tr>`;

  try {
    const users = await adminFetch("/api/admin/users");

    if (!users || users.length === 0) {
      tbody.innerHTML = `<tr><td colspan="6" class="loading-cell">No users found.</td></tr>`;
      return;
    }

    tbody.innerHTML = users.map(u => `
      <tr>
        <td>${u.id}</td>
        <td>${u.full_name}</td>
        <td>${u.email}</td>
        <td><span class="badge badge-${u.role}">${u.role}</span></td>
        <td>${u.created_at ? u.created_at.split("T")[0] : "—"}</td>
        <td>${u.booking_count}</td>
      </tr>
    `).join("");
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="6" class="loading-cell" style="color:#f87171;">${err.message}</td></tr>`;
  }
}

// ── Events ────────────────────────────────────────────────────────────────

async function loadEvents() {
  const tbody = document.getElementById("eventsBody");
  tbody.innerHTML = `<tr><td colspan="9" class="loading-cell">Loading…</td></tr>`;

  try {
    const events = await adminFetch("/api/events");

    if (!events || events.length === 0) {
      tbody.innerHTML = `<tr><td colspan="9" class="loading-cell">No events found.</td></tr>`;
      return;
    }

    tbody.innerHTML = events.map(e => `
      <tr>
        <td>${e.id}</td>
        <td>${e.title}</td>
        <td><span class="badge badge-${e.category}">${e.category}</span></td>
        <td>${e.venue}</td>
        <td>${e.event_date}</td>
        <td>ZMW ${e.ticket_price.toFixed(2)}</td>
        <td>${e.tickets_sold} / ${e.total_tickets}</td>
        <td>
          <span class="badge ${e.is_active ? "badge-confirmed" : "badge-cancelled"}">
            ${e.is_active ? "Active" : "Inactive"}
          </span>
        </td>
        <td>
          ${e.is_active
            ? `<button class="btn-deactivate" onclick="deactivateEvent(${e.id}, this)">Deactivate</button>`
            : "—"
          }
        </td>
      </tr>
    `).join("");
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="9" class="loading-cell" style="color:#f87171;">${err.message}</td></tr>`;
  }
}

async function deactivateEvent(id, btn) {
  if (!confirm("Deactivate this event? It will no longer appear in the listings.")) return;
  btn.disabled    = true;
  btn.textContent = "…";
  try {
    await adminFetch(`/api/events/${id}`, { method: "DELETE" });
    loadEvents();
    loadStats();
  } catch (err) {
    alert(err.message);
    btn.disabled    = false;
    btn.textContent = "Deactivate";
  }
}

// ── Add Event ─────────────────────────────────────────────────────────────

async function addEvent(e) {
  e.preventDefault();
  const btn      = document.getElementById("addEventBtn");
  const errEl    = document.getElementById("addEventError");
  const title    = document.getElementById("eventTitle").value.trim();
  const category = document.getElementById("eventCategory").value;
  const venue    = document.getElementById("eventVenue").value.trim();
  const price    = parseFloat(document.getElementById("eventPrice").value);
  const date     = document.getElementById("eventDate").value;
  const time     = document.getElementById("eventTime").value;
  const capacity = parseInt(document.getElementById("eventCapacity").value, 10);
  const desc     = document.getElementById("eventDescription").value.trim();
  const imgUrl   = document.getElementById("eventImageUrl").value.trim();

  errEl.style.display = "none";

  if (!title || !venue || isNaN(price) || isNaN(capacity) || !date || !time) {
    errEl.textContent   = "Please fill in all required fields.";
    errEl.style.display = "block";
    return;
  }

  btn.disabled    = true;
  btn.textContent = "Adding…";

  try {
    await adminFetch("/api/events", {
      method: "POST",
      body: JSON.stringify({
        title, category, venue,
        ticket_price:  price,
        total_tickets: capacity,
        event_date:    date,
        event_time:    time,
        description:   desc,
        image_url:     imgUrl,
      }),
    });
    document.getElementById("addEventForm").reset();
    loadEvents();
    loadStats();
  } catch (err) {
    errEl.textContent   = err.message;
    errEl.style.display = "block";
  } finally {
    btn.disabled    = false;
    btn.textContent = "Add Event";
  }
}

// ── Bootstrap ─────────────────────────────────────────────────────────────

document.addEventListener("DOMContentLoaded", () => {
  initAdminNav();
  loadStats();
  loadBookings();
  loadUsers();
  loadEvents();
});
