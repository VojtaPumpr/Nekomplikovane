import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { App } from "./App";
import { ApiProvider } from "./hooks/api";
import { LocalStorageTokenStore } from "./platform/web/tokenStore";
import "./theme/index.css";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <ApiProvider tokenStore={new LocalStorageTokenStore()} baseUrl={import.meta.env.VITE_API_BASE_URL ?? ""}>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </ApiProvider>
  </React.StrictMode>,
);
