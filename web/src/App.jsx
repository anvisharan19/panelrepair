import { useEffect, useState } from "react";
import EventPage from "./EventPage.jsx";
import Start from "./Start.jsx";
import { saveEvent, savedEvents } from "./storage.js";

const currentId = () => window.location.hash.slice(1);

export default function App() {
  const [id, setId] = useState(currentId);

  useEffect(() => {
    const update = () => setId(currentId());
    window.addEventListener("hashchange", update);
    return () => window.removeEventListener("hashchange", update);
  }, []);

  const open = (event) => {
    saveEvent(event);
    window.location.hash = event.id;
  };
  const access = savedEvents().find((event) => event.id === id);

  return (
    <>
      <header className="top">
        <a href="#">PanelRepair</a>
      </header>
      <main>
        {access ? (
          <EventPage key={access.id} access={access} />
        ) : (
          <Start open={open} unknownEvent={id !== ""} />
        )}
      </main>
    </>
  );
}
