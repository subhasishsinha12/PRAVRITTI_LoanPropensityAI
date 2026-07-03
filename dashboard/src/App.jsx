import { Route, Routes } from "react-router-dom";
import Sidebar from "./components/Sidebar.jsx";
import AgentDecisions from "./pages/AgentDecisions.jsx";
import CommandCentre from "./pages/CommandCentre.jsx";
import ConsentOpenBanking from "./pages/ConsentOpenBanking.jsx";
import Customer360 from "./pages/Customer360.jsx";
import Governance from "./pages/Governance.jsx";
import LearningLoop from "./pages/LearningLoop.jsx";

export default function App() {
  return (
    <div className="flex h-screen w-screen overflow-hidden bg-navy">
      <Sidebar />
      <main className="flex-1 overflow-y-auto">
        <div className="max-w-7xl mx-auto px-8 py-8">
          <Routes>
            <Route path="/" element={<CommandCentre />} />
            <Route path="/customer" element={<Customer360 />} />
            <Route path="/decisions" element={<AgentDecisions />} />
            <Route path="/consent" element={<ConsentOpenBanking />} />
            <Route path="/governance" element={<Governance />} />
            <Route path="/learning" element={<LearningLoop />} />
          </Routes>
        </div>
      </main>
    </div>
  );
}
