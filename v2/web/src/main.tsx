import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { initReviewHighlighter } from "./edu/reviewHighlighter";
import "./styles.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);

initReviewHighlighter();
