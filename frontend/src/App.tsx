import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { Account } from "./pages/Account";
import { Dashboard } from "./pages/Dashboard";
import { DueToday } from "./pages/DueToday";
import { Login } from "./pages/Login";
import { VerifyEmail } from "./pages/VerifyEmail";
import { QuestionDetail } from "./pages/QuestionDetail";
import { QuestionForm } from "./pages/QuestionForm";
import { QuestionList } from "./pages/QuestionList";
import { RoadmapPage } from "./pages/Roadmap";
import { ThemeProvider } from "./theme";

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: false } },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/verify-email" element={<VerifyEmail />} />
          <Route element={<Layout />}>
            <Route path="/" element={<Navigate to="/questions" replace />} />
            <Route path="/questions" element={<QuestionList />} />
            <Route path="/questions/new" element={<QuestionForm />} />
            <Route path="/questions/:id" element={<QuestionDetail />} />
            <Route path="/questions/:id/edit" element={<QuestionForm />} />
            <Route path="/due" element={<DueToday />} />
            <Route path="/roadmap" element={<RoadmapPage />} />
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/account" element={<Account />} />
          </Route>
        </Routes>
      </BrowserRouter>
      </ThemeProvider>
    </QueryClientProvider>
  );
}
