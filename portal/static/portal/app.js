const page = document.body.dataset.page || "home";
const content = document.getElementById("content");
const flash = document.getElementById("flash");
const title = document.getElementById("page-title");
const sub = document.getElementById("page-sub");
const chip = document.getElementById("session-chip");
let session = null;

const titles = {
  home: ["Home", "Tenant workspace overview"],
  tenants: ["Tenants", "Create and view your company tenant"],
  users: ["Users", "Directory people linked to Keycloak emails"],
  roles: ["Roles & permissions", "Authorize in-app actions after Keycloak sign-in"],
  resources: ["Resources", "Tenant resources that can be linked to tickets"],
  incidents: ["Incidents", "Raise, open, and discuss incident tickets"],
  problems: ["Problems", "Track root-cause problem records"],
  "service-requests": ["Service requests", "Catalog requests for fulfilment"],
  attachments: ["Attachments", "Files linked to tickets and requests"],
  reports: ["Reports", "Counts across the tenant workspace"],
};

function queryId() {
  const value = new URLSearchParams(window.location.search).get("id");
  return value && /^\d+$/.test(value) ? Number(value) : null;
}

function csrfToken() {
  const match = document.cookie.match(/csrftoken=([^;]+)/);
  return match ? decodeURIComponent(match[1]) : "";
}

function showFlash(message, kind) {
  flash.hidden = !message;
  flash.className = "flash " + (kind || "");
  flash.textContent = message || "";
}

async function api(url, options = {}) {
  const headers = Object.assign({ Accept: "application/json" }, options.headers || {});
  if (options.json) {
    headers["Content-Type"] = "application/json";
    headers["X-CSRFToken"] = csrfToken();
    options.body = JSON.stringify(options.json);
  }
  if (options.formData) {
    headers["X-CSRFToken"] = csrfToken();
    options.body = options.formData;
  }
  const response = await fetch(url, Object.assign({}, options, { headers }));
  const text = await response.text();
  let body = {};
  try { body = text ? JSON.parse(text) : {}; } catch (_) { body = { detail: text }; }
  if (response.status === 401) {
    window.location.href = "/oidc/authenticate/";
    throw new Error("Authentication required");
  }
  if (!response.ok) throw new Error(body.detail || "Request failed");
  return body;
}

function el(tag, attrs = {}, children = []) {
  const node = document.createElement(tag);
  Object.entries(attrs).forEach(([key, value]) => {
    if (value == null) return;
    if (key === "className") node.className = value;
    else if (key === "text") node.textContent = value;
    else if (key.startsWith("on") && typeof value === "function") node.addEventListener(key.slice(2).toLowerCase(), value);
    else node.setAttribute(key, value);
  });
  (children || []).forEach((child) => {
    if (child == null) return;
    node.append(typeof child === "string" ? document.createTextNode(child) : child);
  });
  return node;
}

function panel(heading, child) {
  return el("section", { className: "panel" }, [el("h2", { text: heading }), child]);
}

function cellValue(value) {
  if (value == null) return document.createTextNode("");
  if (value instanceof Node) return value;
  return document.createTextNode(String(value));
}

function table(headers, rows, options = {}) {
  const thead = el("thead", {}, [el("tr", {}, headers.map((h) => el("th", { text: h })))]);
  const tbody = el("tbody", {}, rows.map((cols, index) => {
    const row = el("tr", {
      className: options.onRowClick ? "click-row" : "",
      onClick: options.onRowClick ? () => options.onRowClick(index, cols) : null,
    }, cols.map((c) => el("td", {}, [cellValue(c)])));
    return row;
  }));
  return el("table", { className: "ps-table" }, [thead, tbody]);
}

function field(label, name, opts = {}) {
  let input;
  if (opts.type === "textarea") {
    input = el("textarea", { name, required: opts.required ? "required" : null });
    if (opts.value) input.value = opts.value;
  } else if (opts.type === "select") {
    input = el("select", { name }, (opts.options || []).map((o) => el("option", { value: o.value, text: o.label })));
  } else {
    input = el("input", {
      name,
      type: opts.type || "text",
      required: opts.required ? "required" : null,
      value: opts.value || "",
      placeholder: opts.placeholder || "",
    });
  }
  if (!opts.required) input.removeAttribute("required");
  return el("label", { className: opts.full ? "full" : "" }, [document.createTextNode(label), input]);
}

function formFrom(fields, onSubmit, buttonText) {
  const form = el("form", { className: "grid-form" }, fields.concat([
    el("div", { className: "full" }, [
      el("button", { className: "ps-submit", type: "submit", text: buttonText || "Save" }),
    ]),
  ]));
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    showFlash("");
    const data = Object.fromEntries(new FormData(form).entries());
    try {
      await onSubmit(data, form);
    } catch (err) {
      showFlash(err.message, "error");
    }
  });
  return form;
}

function downloadLink(url, label) {
  return el("a", { href: url, text: label || "Download", target: "_blank" });
}

function externalLink(url, label) {
  return el("a", { href: url, text: label || url, target: "_blank", rel: "noopener noreferrer" });
}

async function loadSession() {
  session = await api("/api/session/");
  const tenantName = session.tenant ? session.tenant.name : "No tenant yet";
  chip.textContent = `${session.email} · ${tenantName}`;
  document.querySelectorAll("#nav-links a").forEach((link) => {
    link.classList.toggle("active", link.dataset.nav === page);
  });
  const meta = titles[page] || titles.home;
  title.textContent = meta[0];
  sub.textContent = meta[1];
}


function closeModal() {
  const existing = document.querySelector('.modal-backdrop');
  if (existing) existing.remove();
}

function openModal(heading, subtitle, bodyNode) {
  closeModal();
  const backdrop = el('div', { className: 'modal-backdrop', onClick: (event) => {
    if (event.target === backdrop) closeModal();
  }});
  const card = el('div', { className: 'modal-card' }, [
    el('h2', { text: heading }),
    el('p', { className: 'modal-sub', text: subtitle || '' }),
    bodyNode,
  ]);
  backdrop.append(card);
  document.body.append(backdrop);
  return backdrop;
}

function peopleOptions(users, includeBlank = true) {
  const options = includeBlank ? [{ value: '', label: 'Unassigned' }] : [];
  return options.concat((users || []).map((u) => ({
    value: String(u.id),
    label: `${u.first_name} ${u.last_name}`.trim() || u.email,
  })));
}

function resourceOptions(resources) {
  return (resources || []).length
    ? resources.map((r) => ({
        value: String(r.id),
        label: `${r.name}${r.identifier ? ' (' + r.identifier + ')' : ''}`,
      }))
    : [{ value: '', label: 'No resources yet' }];
}

async function attachFiles(entityType, entityId, fileList) {
  for (const file of Array.from(fileList || [])) {
    const formData = new FormData();
    formData.set('entity_type', entityType);
    formData.set('entity_id', String(entityId));
    formData.set('file', file);
    await api('/api/attachments/', { method: 'POST', formData });
  }
}

async function attachResources(entityType, entityId, resourceIds) {
  for (const resourceId of resourceIds || []) {
    if (!resourceId) continue;
    await api('/api/resource-links/', {
      method: 'POST',
      json: {
        entity_type: entityType,
        entity_id: entityId,
        link_kind: 'resource',
        resource_id: Number(resourceId),
      },
    });
  }
}

async function attachOtherLink(entityType, entityId, url, label) {
  if (!url) return;
  await api('/api/resource-links/', {
    method: 'POST',
    json: {
      entity_type: entityType,
      entity_id: entityId,
      link_kind: 'other',
      other_url: url,
      other_label: label || '',
    },
  });
}

function resourceAttachForm(entityType, entityId, resources, onDone) {
  const kindSelect = field("Attach as", "link_kind", {
    type: "select",
    options: [
      { value: "resource", label: "Existing resource" },
      { value: "other", label: "Others (hyperlink)" },
    ],
  });
  const resourceField = field("Resource", "resource_id", {
    type: "select",
    options: resources.length
      ? resources.map((r) => ({ value: String(r.id), label: `${r.name}${r.identifier ? " (" + r.identifier + ")" : ""}` }))
      : [{ value: "", label: "Create a resource first" }],
  });
  const urlField = field("Hyperlink", "other_url", { placeholder: "https://...", full: true });
  const labelField = field("Link label", "other_label", { placeholder: "Optional label" });
  urlField.hidden = true;
  labelField.hidden = true;
  kindSelect.querySelector("select").addEventListener("change", (event) => {
    const other = event.target.value === "other";
    resourceField.hidden = other;
    urlField.hidden = !other;
    labelField.hidden = !other;
  });
  return formFrom([kindSelect, resourceField, urlField, labelField], async (data) => {
    const payload = {
      entity_type: entityType,
      entity_id: entityId,
      link_kind: data.link_kind,
    };
    if (data.link_kind === "other") {
      payload.other_url = data.other_url;
      payload.other_label = data.other_label;
    } else {
      payload.resource_id = Number(data.resource_id);
    }
    await api("/api/resource-links/", { method: "POST", json: payload });
    showFlash("Resource link saved.", "ok");
    await onDone();
  }, "Attach resource");
}

function fileUploadForm(entityType, entityId, onDone) {
  const form = el("form", { className: "grid-form" }, [
    el("label", { className: "full" }, [
      document.createTextNode("File"),
      el("input", { name: "file", type: "file", required: "required" }),
    ]),
    el("div", { className: "full" }, [el("button", { className: "ps-submit", type: "submit", text: "Upload file" })]),
  ]);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    showFlash("");
    try {
      const formData = new FormData(form);
      formData.set("entity_type", entityType);
      formData.set("entity_id", String(entityId));
      await api("/api/attachments/", { method: "POST", formData });
      showFlash("File uploaded.", "ok");
      await onDone();
    } catch (err) {
      showFlash(err.message, "error");
    }
  });
  return form;
}

function renderLinkedResources(links) {
  if (!links.length) return el("p", { text: "No resources linked yet." });
  return el("div", { className: "link-list" }, [
    table(
      ["Kind", "Resource / Link", "Created"],
      links.map((link) => [
        link.link_kind === "other" ? "Others" : "Resource",
        link.link_kind === "other"
          ? externalLink(link.other_url, link.other_label || link.other_url)
          : (link.resource ? `${link.resource.name}${link.resource.identifier ? " (" + link.resource.identifier + ")" : ""}` : ""),
        link.created_at,
      ]),
    ),
  ]);
}

function renderFiles(files) {
  if (!files.length) return el("p", { text: "No files attached yet." });
  return table(
    ["File", "Size", "Created", "Download"],
    files.map((file) => [
      file.file_name,
      file.size_bytes,
      file.created_at,
      downloadLink(file.download_url, "Download"),
    ]),
  );
}

async function renderHome() {
  content.replaceChildren(
    panel("Workspace", el("div", {}, [
      el("p", { text: session.tenant
        ? `Signed into ${session.tenant.name} (${session.tenant.email_domain}).`
        : "Create a tenant for your email domain to unlock the workspace." }),
      el("p", { text: `Permissions: ${(session.permissions || []).join(", ") || "none"}` }),
    ])),
  );
  if (session.tenant) {
    const report = await api("/api/reports/");
    const stats = el("div", { className: "stats" }, Object.entries(report.summary).map(([key, value]) =>
      el("div", { className: "stat" }, [el("span", { text: key.replaceAll("_", " ") }), el("strong", { text: String(value) })])
    ));
    content.append(panel("At a glance", stats));
  }
}

async function renderTenants() {
  const data = await api("/api/tenants/");
  const list = panel("Your tenant", data.results.length
    ? table(["Code", "Name", "Domain", "Status", "Admin"], data.results.map((t) => [t.code, t.name, t.email_domain, t.status, t.admin_email]))
    : el("p", { text: "No tenant for this domain yet." }));
  content.replaceChildren(list);
  if (!data.results.length) {
    const create = formFrom([
      field("Code", "code", { required: true, placeholder: "itsm_00001" }),
      field("Name", "name", { required: true }),
      field("Taxation number", "taxation_number", { required: true }),
      field("Email", "email", { required: true, value: session.email }),
      field("Phone", "phone", { required: true }),
      field("Address", "address", { required: true, full: true }),
      field("City", "city"),
      field("State", "state"),
      field("Zip", "zip_code"),
      field("Country", "country"),
      field("Start date", "start_date", { type: "date", required: true }),
      field("Employee size", "employee_size", { type: "number", required: true, value: "10" }),
      field("Admin email", "admin_email", { required: true, value: session.email }),
    ], async (data) => {
      await api("/api/tenants/", { method: "POST", json: data });
      showFlash("Tenant created.", "ok");
      session = await api("/api/session/");
      await renderTenants();
    }, "Create tenant");
    content.append(panel("Create tenant for @" + session.domain, create));
  }
}

async function renderUsers() {
  const [users, roles] = await Promise.all([api("/api/users/"), api("/api/roles/")]);
  content.replaceChildren(
    panel("Directory", table(
      ["Name", "Email", "Designation", "Status", "Roles"],
      users.results.map((u) => [
        `${u.first_name} ${u.last_name}`.trim(),
        u.email,
        u.designation,
        u.status,
        (u.roles || []).map((r) => r.name).join(", "),
      ]),
    )),
    panel("Add user", formFrom([
      field("First name", "first_name", { required: true }),
      field("Last name", "last_name", { required: true }),
      field("Email", "email", { required: true, placeholder: `name@${session.domain}` }),
      field("Phone", "phone"),
      field("Designation", "designation"),
      field("Role", "role_id", {
        type: "select",
        options: [{ value: "", label: "No role" }].concat(roles.results.map((r) => ({ value: String(r.id), label: r.name }))),
      }),
    ], async (data) => {
      if (data.role_id) data.role_id = Number(data.role_id);
      else delete data.role_id;
      await api("/api/users/", { method: "POST", json: data });
      showFlash("User created. They sign in through Keycloak.", "ok");
      await renderUsers();
    }, "Add user")),
  );
}

async function renderRoles() {
  const [roles, permissions] = await Promise.all([api("/api/roles/"), api("/api/permissions/")]);
  content.replaceChildren(
    panel("Roles", table(
      ["Name", "Description", "Permissions"],
      roles.results.map((r) => [r.name, r.description, (r.permissions || []).map((p) => p.code).join(", ")]),
    )),
    panel("Create role", formFrom([
      field("Name", "name", { required: true }),
      field("Description", "description", { full: true }),
      field("Permission ids (comma separated)", "permission_ids", {
        full: true,
        placeholder: permissions.results.map((p) => `${p.id}:${p.code}`).join(", "),
      }),
    ], async (data) => {
      const ids = String(data.permission_ids || "")
        .split(",")
        .map((part) => part.trim().split(":")[0])
        .filter(Boolean)
        .map(Number)
        .filter((n) => !Number.isNaN(n));
      await api("/api/roles/", {
        method: "POST",
        json: { name: data.name, description: data.description, permission_ids: ids },
      });
      showFlash("Role created.", "ok");
      await renderRoles();
    }, "Create role")),
    panel("Permission catalog", table(
      ["ID", "Code", "Name"],
      permissions.results.map((p) => [p.id, p.code, p.name]),
    )),
  );
}

async function renderResources() {
  const data = await api("/api/resources/");
  content.replaceChildren(
    panel("Tenant resources", table(
      ["ID", "Name", "Type", "Identifier", "Status"],
      data.results.map((r) => [r.id, r.name, r.resource_type, r.identifier, r.status]),
    )),
    panel("Register resource", formFrom([
      field("Name", "name", { required: true }),
      field("Type", "resource_type", { placeholder: "server, app, network..." }),
      field("Identifier", "identifier", { placeholder: "hostname / asset tag" }),
      field("Description", "description", { type: "textarea", full: true }),
    ], async (data) => {
      await api("/api/resources/", { method: "POST", json: data });
      showFlash("Resource registered.", "ok");
      await renderResources();
    }, "Register resource")),
  );
}

async function renderIncidentDetail(incidentId) {
  const [detail, resources] = await Promise.all([
    api(`/api/incidents/${incidentId}/`),
    api("/api/resources/"),
  ]);
  title.textContent = `Incident #${detail.id}`;
  sub.textContent = detail.title;

  const commentsBox = el("div", { className: "comment-scroll" },
    detail.comments.length
      ? detail.comments.map((comment) => el("div", { className: "comment-item" }, [
          el("div", { className: "comment-meta", text: `${comment.created_at} · ${comment.created_by_sub || "user"}` }),
          el("div", { text: comment.body }),
        ]))
      : [el("p", { text: "No comments yet. Add the first one below." })],
  );

  const reload = () => renderIncidentDetail(incidentId);
  content.replaceChildren(
    el("div", { className: "detail-actions" }, [
      el("a", { href: "/app/incidents/", text: "← Back to incidents" }),
    ]),
    panel("Details", el("div", {}, [
      el("p", { text: `Priority: ${detail.priority || "-"}` }),
      el("p", { text: `State: ${detail.workflow_state || "-"}` }),
      el("p", { text: `Assignee: ${detail.assignee || "-"}` }),
      el("p", { text: `Reporter: ${detail.reporter || "-"}` }),
      el("p", { text: `Customer: ${detail.customer || "-"}` }),
      el("p", { text: detail.description || "No description." }),
    ])),
    panel("Comments", el("div", {}, [
      commentsBox,
      formFrom([
        field("Add comment", "body", { type: "textarea", required: true, full: true }),
      ], async (data) => {
        await api(`/api/incidents/${incidentId}/comments/`, { method: "POST", json: data });
        showFlash("Comment added.", "ok");
        await reload();
      }, "Post comment"),
    ])),
    panel("Linked resources", el("div", {}, [
      renderLinkedResources(detail.resources || []),
      resourceAttachForm("incident", incidentId, resources.results || [], reload),
    ])),
    panel("Files", el("div", {}, [
      renderFiles(detail.attachments || []),
      fileUploadForm("incident", incidentId, reload),
    ])),
  );
}

function openIncidentCreateModal(users, resources, onCreated) {
  const form = el("form", { className: "grid-form" }, [
    field("Title", "title", { required: true, full: true }),
    field("Description", "description", { type: "textarea", full: true }),
    field("Customer name", "customer_name", { value: "Default Customer" }),
    field("Priority", "priority", {
      type: "select",
      options: ["Low", "Medium", "High", "Critical"].map((v) => ({ value: v, label: v })),
    }),
    field("Assign to", "assignee_id", { type: "select", options: peopleOptions(users) }),
    field("Reporter", "reporter_id", { type: "select", options: peopleOptions(users) }),
    field("Attach resources", "resource_ids", {
      type: "select",
      options: resourceOptions(resources),
      full: true,
    }),
    field("Others hyperlink", "other_url", { placeholder: "https://...", full: true }),
    field("Others label", "other_label", { placeholder: "Optional label" }),
    el("label", { className: "full" }, [
      document.createTextNode("Files"),
      el("input", { name: "files", type: "file", multiple: "multiple" }),
    ]),
    el("div", { className: "modal-actions full" }, [
      el("button", { className: "ps-submit ghost", type: "button", text: "Cancel", onClick: () => closeModal() }),
      el("button", { className: "ps-submit", type: "submit", text: "Create incident" }),
    ]),
  ]);
  // Make resource select multi
  const resourceSelect = form.querySelector('select[name="resource_ids"]');
  if (resourceSelect) resourceSelect.setAttribute("multiple", "multiple");

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    showFlash("");
    try {
      const raw = new FormData(form);
      const payload = {
        title: raw.get("title"),
        description: raw.get("description"),
        customer_name: raw.get("customer_name"),
        priority: raw.get("priority"),
        assignee_id: raw.get("assignee_id") || null,
        reporter_id: raw.get("reporter_id") || null,
      };
      const created = await api("/api/incidents/", { method: "POST", json: payload });
      const selectedResources = Array.from(resourceSelect ? resourceSelect.selectedOptions : []).map((o) => o.value);
      await attachResources("incident", created.id, selectedResources);
      await attachOtherLink("incident", created.id, raw.get("other_url"), raw.get("other_label"));
      await attachFiles("incident", created.id, form.querySelector('input[name="files"]').files);
      closeModal();
      showFlash("Incident created.", "ok");
      await onCreated(created);
    } catch (err) {
      showFlash(err.message, "error");
    }
  });
  openModal("Create incident", "Wide create form with assignee, resources, and file attachments.", form);
}

async function renderIncidents() {
  const incidentId = queryId();
  if (incidentId) return renderIncidentDetail(incidentId);

  const params = new URLSearchParams(window.location.search);
  const query = {
    q: params.get("q") || "",
    id: params.get("search_id") || "",
    title: params.get("search_title") || "",
    assignee: params.get("search_assignee") || "",
    reporter: params.get("search_reporter") || "",
  };
  const qs = new URLSearchParams();
  Object.entries(query).forEach(([key, value]) => {
    if (value) qs.set(key === "q" ? "q" : key.replace(/^search_/, "") === key ? key : key.replace(/^search_/, ""), value);
  });
  // Build API query cleanly
  const apiQs = new URLSearchParams();
  if (query.q) apiQs.set("q", query.q);
  if (query.id) apiQs.set("id", query.id);
  if (query.title) apiQs.set("title", query.title);
  if (query.assignee) apiQs.set("assignee", query.assignee);
  if (query.reporter) apiQs.set("reporter", query.reporter);

  const [data, users, resources] = await Promise.all([
    api(`/api/incidents/${apiQs.toString() ? "?" + apiQs.toString() : ""}`),
    api("/api/users/"),
    api("/api/resources/"),
  ]);

  const search = el("form", { className: "toolbar" }, [
    el("label", {}, [document.createTextNode("Quick search"), el("input", { name: "q", value: query.q, placeholder: "id, title, assignee, reporter" })]),
    el("label", {}, [document.createTextNode("ID"), el("input", { name: "search_id", value: query.id, placeholder: "123" })]),
    el("label", {}, [document.createTextNode("Title"), el("input", { name: "search_title", value: query.title })]),
    el("label", {}, [document.createTextNode("Assignee"), el("input", { name: "search_assignee", value: query.assignee })]),
    el("label", {}, [document.createTextNode("Reporter"), el("input", { name: "search_reporter", value: query.reporter })]),
    el("button", { className: "ps-submit", type: "submit", text: "Search" }),
    el("button", { className: "ps-submit", type: "button", text: "New incident", onClick: () => {
      openIncidentCreateModal(users.results || [], resources.results || [], async (created) => {
        window.location.href = `/app/incidents/?id=${created.id}`;
      });
    }}),
  ]);
  search.addEventListener("submit", (event) => {
    event.preventDefault();
    const formData = new FormData(search);
    const next = new URLSearchParams();
    ["q", "search_id", "search_title", "search_assignee", "search_reporter"].forEach((key) => {
      const value = String(formData.get(key) || "").trim();
      if (value) next.set(key, value);
    });
    window.location.href = `/app/incidents/${next.toString() ? "?" + next.toString() : ""}`;
  });

  content.replaceChildren(
    panel("Incidents", el("div", {}, [
      search,
      table(
        ["ID", "Title", "Assignee", "Reporter", "Priority", "State", "Created"],
        data.results.map((r) => [r.id, r.title, r.assignee, r.reporter, r.priority, r.workflow_state, r.created_at]),
        {
          onRowClick: (index) => {
            window.location.href = `/app/incidents/?id=${data.results[index].id}`;
          },
        },
      ),
    ])),
  );
}

function openTicketCreateModal(kind, users, resources, onCreated) {
  const isProblem = kind === "problem";
  const isRequest = kind === "service_request";
  const fields = [];
  if (isProblem) {
    fields.push(field("Problem statement", "problem_statement", { required: true, full: true }));
  } else if (isRequest) {
    fields.push(field("Title", "title", { required: true, full: true }));
    fields.push(field("Catalog item", "catalog_item", { required: true }));
    fields.push(field("Requested for email", "requested_for_email", { value: session.email }));
    fields.push(field("Priority", "priority", {
      type: "select",
      options: ["low", "medium", "high", "critical"].map((v) => ({ value: v, label: v })),
    }));
    fields.push(field("Needed by", "needed_by", { type: "date" }));
  }
  fields.push(field("Description", "description", { type: "textarea", full: true }));
  fields.push(field("Attach resources", "resource_ids", {
    type: "select",
    options: resourceOptions(resources),
    full: true,
  }));
  fields.push(field("Others hyperlink", "other_url", { placeholder: "https://...", full: true }));
  fields.push(field("Others label", "other_label"));
  fields.push(el("label", { className: "full" }, [
    document.createTextNode("Files"),
    el("input", { name: "files", type: "file", multiple: "multiple" }),
  ]));
  fields.push(el("div", { className: "modal-actions full" }, [
    el("button", { className: "ps-submit ghost", type: "button", text: "Cancel", onClick: () => closeModal() }),
    el("button", { className: "ps-submit", type: "submit", text: isProblem ? "Create problem" : "Create request" }),
  ]));

  const form = el("form", { className: "grid-form" }, fields);
  const resourceSelect = form.querySelector('select[name="resource_ids"]');
  if (resourceSelect) resourceSelect.setAttribute("multiple", "multiple");

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    showFlash("");
    try {
      const raw = new FormData(form);
      let created;
      if (isProblem) {
        created = await api("/api/problems/", {
          method: "POST",
          json: {
            problem_statement: raw.get("problem_statement"),
            description: raw.get("description"),
          },
        });
      } else {
        created = await api("/api/service-requests/", {
          method: "POST",
          json: {
            title: raw.get("title"),
            catalog_item: raw.get("catalog_item"),
            requested_for_email: raw.get("requested_for_email"),
            priority: raw.get("priority"),
            needed_by: raw.get("needed_by"),
            description: raw.get("description"),
          },
        });
      }
      const entityType = isProblem ? "problem" : "service_request";
      const selectedResources = Array.from(resourceSelect ? resourceSelect.selectedOptions : []).map((o) => o.value);
      await attachResources(entityType, created.id, selectedResources);
      await attachOtherLink(entityType, created.id, raw.get("other_url"), raw.get("other_label"));
      await attachFiles(entityType, created.id, form.querySelector('input[name="files"]').files);
      closeModal();
      showFlash(isProblem ? "Problem created." : "Service request created.", "ok");
      await onCreated(created);
    } catch (err) {
      showFlash(err.message, "error");
    }
  });

  openModal(
    isProblem ? "Create problem" : "Create service request",
    "Attach files and resources while creating the record.",
    form,
  );
}

async function renderProblemDetail(problemId) {
  const [detail, resources] = await Promise.all([
    api(`/api/problems/${problemId}/`),
    api("/api/resources/"),
  ]);
  title.textContent = `Problem #${detail.id}`;
  sub.textContent = detail.problem_statement;
  const reload = () => renderProblemDetail(problemId);
  content.replaceChildren(
    el("div", { className: "detail-actions" }, [
      el("a", { href: "/app/problems/", text: "← Back to problems" }),
    ]),
    panel("Details", el("div", {}, [
      el("p", { text: `Priority: ${detail.priority || "-"}` }),
      el("p", { text: `State: ${detail.workflow_state || "-"}` }),
      el("p", { text: detail.description || "No description." }),
    ])),
    panel("Linked resources", el("div", {}, [
      renderLinkedResources(detail.resources || []),
      resourceAttachForm("problem", problemId, resources.results || [], reload),
    ])),
    panel("Files", el("div", {}, [
      renderFiles(detail.attachments || []),
      fileUploadForm("problem", problemId, reload),
    ])),
  );
}

async function renderProblems() {
  const problemId = queryId();
  if (problemId) return renderProblemDetail(problemId);

  const [data, users, resources] = await Promise.all([
    api("/api/problems/"),
    api("/api/users/"),
    api("/api/resources/"),
  ]);
  content.replaceChildren(
    panel("Problems", el("div", {}, [
      el("div", { className: "toolbar" }, [
        el("button", {
          className: "ps-submit",
          type: "button",
          text: "New problem",
          onClick: () => openTicketCreateModal("problem", users.results || [], resources.results || [], async (created) => {
            window.location.href = `/app/problems/?id=${created.id}`;
          }),
        }),
      ]),
      table(
        ["ID", "Statement", "Priority", "State", "Created"],
        data.results.map((r) => [r.id, r.problem_statement, r.priority, r.workflow_state, r.created_at]),
        {
          onRowClick: (index) => {
            window.location.href = `/app/problems/?id=${data.results[index].id}`;
          },
        },
      ),
    ])),
  );
}

async function renderServiceRequestDetail(requestId) {
  const [detail, resources] = await Promise.all([
    api(`/api/service-requests/${requestId}/`),
    api("/api/resources/"),
  ]);
  title.textContent = `Service request #${detail.id}`;
  sub.textContent = detail.title;
  const reload = () => renderServiceRequestDetail(requestId);
  content.replaceChildren(
    el("div", { className: "detail-actions" }, [
      el("a", { href: "/app/service-requests/", text: "← Back to service requests" }),
    ]),
    panel("Details", el("div", {}, [
      el("p", { text: `Catalog: ${detail.catalog_item}` }),
      el("p", { text: `Priority: ${detail.priority}` }),
      el("p", { text: `Status: ${detail.status}` }),
      el("p", { text: detail.description || "No description." }),
    ])),
    panel("Linked resources", el("div", {}, [
      renderLinkedResources(detail.resources || []),
      resourceAttachForm("service_request", requestId, resources.results || [], reload),
    ])),
    panel("Files", el("div", {}, [
      renderFiles(detail.attachments || []),
      fileUploadForm("service_request", requestId, reload),
    ])),
  );
}

async function renderServiceRequests() {
  const requestId = queryId();
  if (requestId) return renderServiceRequestDetail(requestId);

  const [data, users, resources] = await Promise.all([
    api("/api/service-requests/"),
    api("/api/users/"),
    api("/api/resources/"),
  ]);
  content.replaceChildren(
    panel("Service requests", el("div", {}, [
      el("div", { className: "toolbar" }, [
        el("button", {
          className: "ps-submit",
          type: "button",
          text: "New service request",
          onClick: () => openTicketCreateModal("service_request", users.results || [], resources.results || [], async (created) => {
            window.location.href = `/app/service-requests/?id=${created.id}`;
          }),
        }),
      ]),
      table(
        ["ID", "Title", "Catalog", "Priority", "Status", "Created"],
        data.results.map((r) => [r.id, r.title, r.catalog_item, r.priority, r.status, r.created_at]),
        {
          onRowClick: (index) => {
            window.location.href = `/app/service-requests/?id=${data.results[index].id}`;
          },
        },
      ),
    ])),
  );
}

async function renderAttachments() {
  const [attachments, incidents, problems, requests] = await Promise.all([
    api("/api/attachments/"),
    api("/api/incidents/"),
    api("/api/problems/"),
    api("/api/service-requests/"),
  ]);
  const entityOptions = []
    .concat(incidents.results.map((r) => ({ value: `incident:${r.id}`, label: `Incident #${r.id} ${r.title}` })))
    .concat(problems.results.map((r) => ({ value: `problem:${r.id}`, label: `Problem #${r.id} ${r.problem_statement}` })))
    .concat(requests.results.map((r) => ({ value: `service_request:${r.id}`, label: `Request #${r.id} ${r.title}` })));

  const uploadForm = el("form", { className: "grid-form" }, [
    field("Link to", "entity", {
      type: "select",
      options: entityOptions.length ? entityOptions : [{ value: "", label: "Create a ticket first" }],
    }),
    el("label", { className: "full" }, [
      document.createTextNode("File"),
      el("input", { name: "file", type: "file", required: "required" }),
    ]),
    el("div", { className: "full" }, [el("button", { className: "ps-submit", type: "submit", text: "Upload" })]),
  ]);
  uploadForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    showFlash("");
    try {
      const formData = new FormData(uploadForm);
      const entity = String(formData.get("entity") || "");
      const [entity_type, entity_id] = entity.split(":");
      formData.delete("entity");
      formData.set("entity_type", entity_type || "");
      formData.set("entity_id", entity_id || "");
      await api("/api/attachments/", { method: "POST", formData });
      showFlash("Attachment uploaded.", "ok");
      await renderAttachments();
    } catch (err) {
      showFlash(err.message, "error");
    }
  });

  content.replaceChildren(
    panel("Attachments", table(
      ["ID", "Entity", "File", "Size", "Created", "Download"],
      attachments.results.map((r) => [
        r.id,
        `${r.entity_type} #${r.entity_id}`,
        r.file_name,
        r.size_bytes,
        r.created_at,
        downloadLink(r.download_url, "Download"),
      ]),
    )),
    panel("Upload attachment", uploadForm),
  );
}

async function renderReports() {
  const report = await api("/api/reports/");
  const stats = el("div", { className: "stats" }, Object.entries(report.summary).map(([key, value]) =>
    el("div", { className: "stat" }, [el("span", { text: key.replaceAll("_", " ") }), el("strong", { text: String(value) })])
  ));
  content.replaceChildren(
    panel("Summary", stats),
    panel("Incidents by state", table(["State", "Total"], report.incidents_by_state.map((r) => [r.name, r.total]))),
    panel("Problems by state", table(["State", "Total"], report.problems_by_state.map((r) => [r.name, r.total]))),
    panel("Requests by status", table(["Status", "Total"], report.requests_by_status.map((r) => [r.name, r.total]))),
  );
}

const renderers = {
  home: renderHome,
  tenants: renderTenants,
  users: renderUsers,
  roles: renderRoles,
  resources: renderResources,
  incidents: renderIncidents,
  problems: renderProblems,
  "service-requests": renderServiceRequests,
  attachments: renderAttachments,
  reports: renderReports,
};

(async function boot() {
  try {
    await loadSession();
    await (renderers[page] || renderHome)();
  } catch (err) {
    showFlash(err.message, "error");
    title.textContent = "Workspace";
    sub.textContent = "Sign in through Keycloak to continue.";
    content.replaceChildren(el("a", { className: "ps-submit", href: "/oidc/authenticate/", text: "Sign in" }));
  }
})();
