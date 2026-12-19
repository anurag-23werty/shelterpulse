import "@fontsource/overpass/latin-600.css";
import "@fontsource/overpass/latin-800.css";
import React from "react";
import ReactDOM from "react-dom/client";
import { Amplify } from "aws-amplify";
import App from "./App";
import { cognitoUserPoolsTokenProvider } from "aws-amplify/auth/cognito";
import { sessionStorage as authSessionStorage } from "aws-amplify/utils";
import { StaffProvider, staffConfigured, trainingMode } from "./auth/staff";
import "maplibre-gl/dist/maplibre-gl.css";
import "./styles.css";

if (staffConfigured && !trainingMode) Amplify.configure({
  Auth: { Cognito: {
    userPoolId: import.meta.env.VITE_USER_POOL_ID ?? "",
    userPoolClientId: import.meta.env.VITE_USER_POOL_CLIENT_ID ?? "",
  } },
});

cognitoUserPoolsTokenProvider.setKeyValueStorage(authSessionStorage);

ReactDOM.createRoot(document.getElementById("root")!).render(<React.StrictMode><StaffProvider><App /></StaffProvider></React.StrictMode>);
if ("serviceWorker" in navigator) window.addEventListener("load", () => { void navigator.serviceWorker.register("/sw.js"); });
