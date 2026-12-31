import { lazy } from "react";
import { createBrowserRouter, RouterProvider } from "react-router-dom";
import Account from "./auth/Account";
import { Private, useAuth } from "./auth/AuthContext";
import Layout from "./components/Layout";
import { Crashed, NotFound } from "./components/Notice";
import Search from "./pages/Search";

const Collections = lazy(() => import("./pages/Collections"));
const Daily = lazy(() => import("./pages/Daily"));
const History = lazy(() => import("./pages/History"));
const Landing = lazy(() => import("./pages/Landing"));
const Map = lazy(() => import("./pages/Map"));
const More = lazy(() => import("./pages/More"));
const PastSearch = lazy(() => import("./pages/PastSearch"));
const Shared = lazy(() => import("./pages/Shared"));
const Usage = lazy(() => import("./pages/Usage"));

function Home() {
  return useAuth().status === "guest" ? <Landing /> : <Private><Search /></Private>;
}

const router = createBrowserRouter([
  {
    element: <Layout />,
    errorElement: <Crashed />,
    children: [
      {
        // Again here, so the header stays when a page fails.
        errorElement: <Crashed />,
        children: [
          { path: "/", element: <Home /> },
          { path: "/login", element: <Account key="login" mode="login" /> },
          { path: "/register", element: <Account key="register" mode="register" /> },
          { path: "/s/:token", element: <Shared /> },
          { path: "/searches/:id", element: <Private><PastSearch /></Private> },
          { path: "/history", element: <Private><History /></Private> },
          { path: "/collections", element: <Private><Collections /></Private> },
          { path: "/constellation", element: <Private><Map /></Private> },
          { path: "/challenge", element: <Private><Daily /></Private> },
          { path: "/analytics", element: <Private><Usage /></Private> },
          { path: "/more", element: <Private><More /></Private> },
          { path: "*", element: <NotFound /> },
        ],
      },
    ],
  },
]);

export default function App() {
  return <RouterProvider router={router} />;
}
