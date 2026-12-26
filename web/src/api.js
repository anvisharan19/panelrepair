export async function request(path, { method = "GET", key, body } = {}) {
  let response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: {
        ...(body && { "Content-Type": "application/json" }),
        ...(key && { Authorization: `Bearer ${key}` }),
      },
      body: body && JSON.stringify(body),
    });
  } catch {
    throw new Error("Cannot reach PanelRepair. Check your connection and try again.");
  }
  if (response.status === 204) return null;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const error = new Error(explain(data?.detail) ?? `Something failed (${response.status}).`);
    error.status = response.status;
    throw error;
  }
  return data;
}

// Validation errors arrive as a list, everything else as a sentence.
function explain(detail) {
  if (Array.isArray(detail)) {
    return detail.map((item) => `${item.loc.slice(1).join(" ")}: ${item.msg}`).join(". ");
  }
  return detail;
}
