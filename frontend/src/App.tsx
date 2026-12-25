import { useState } from "react";
import { Layout, type NavTab } from "./components/Layout";
import { AddressBooksPage } from "./pages/AddressBooksPage";
import { CustomersPage } from "./pages/CustomersPage";
import { DashboardPage } from "./pages/DashboardPage";
import { DomainsPage } from "./pages/DomainsPage";
import { FilesPage } from "./pages/FilesPage";
import { SegmentsPage } from "./pages/SegmentsPage";
import { SendPulsePage } from "./pages/SendPulsePage";

export function App() {
  const [activeTab, setActiveTab] = useState<NavTab>("dashboard");

  return (
    <Layout activeTab={activeTab} onSelectTab={setActiveTab}>
      {activeTab === "dashboard" && <DashboardPage onNavigate={setActiveTab} />}
      {activeTab === "files" && <FilesPage />}
      {activeTab === "customers" && <CustomersPage />}
      {activeTab === "segments" && <SegmentsPage />}
      {activeTab === "address-books" && <AddressBooksPage />}
      {activeTab === "domains" && <DomainsPage />}
      {activeTab === "sendpulse" && <SendPulsePage />}
    </Layout>
  );
}

export default App;
