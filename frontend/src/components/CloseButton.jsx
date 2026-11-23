import React from "react";

export default function CloseButton({ onClick, title = "Закрыть" }) {
  return <button className="x" onClick={onClick} title={title} aria-label={title}>✕</button>;
}
