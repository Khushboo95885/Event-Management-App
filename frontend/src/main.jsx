import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { Provider } from "react-redux";
import { BrowserRouter } from "react-router-dom";
import "@cloudscape-design/global-styles/index.css";
import App from "./App.jsx";
import FlashMessages from "./components/FlashMessages.jsx";
import SessionManager from "./components/SessionManager.jsx";
import { store } from "./store";
import "./index.css";

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <Provider store={store}>
      <BrowserRouter>
        <FlashMessages />
        <SessionManager />
        <App />
      </BrowserRouter>
    </Provider>
  </StrictMode>,
);
