// Remembers events and the organizer's name in this browser only.
const EVENTS = "panelrepair.events";
const NAME = "panelrepair.name";

export function savedEvents() {
  try {
    return JSON.parse(localStorage.getItem(EVENTS)) ?? [];
  } catch {
    return [];
  }
}

export function saveEvent(event) {
  const others = savedEvents().filter((saved) => saved.id !== event.id);
  localStorage.setItem(EVENTS, JSON.stringify([event, ...others]));
}

export function forgetEvent(id) {
  localStorage.setItem(EVENTS, JSON.stringify(savedEvents().filter((event) => event.id !== id)));
}

export const savedName = () => localStorage.getItem(NAME) ?? "";
export const saveName = (name) => localStorage.setItem(NAME, name);

// The access code is the event id and its organizer key in one piece, easy to copy.
export const accessCode = ({ id, key }) => `${id}.${key}`;

export function readAccessCode(code) {
  const [id, key, ...rest] = code.trim().split(".");
  return id && key && rest.length === 0 ? { id, key } : null;
}
