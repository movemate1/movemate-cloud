import "./App.css";
import Navbar from "./components/Navbar";
import Home from "./pages/Home";
import Subscriptions from "./pages/Subscriptions";
import Analysis from "./pages/Analysis";
import Settings from "./pages/Settings";
import About from "./pages/About";
import { BrowserRouter, Routes, Route } from "react-router-dom";

function App() {
  return (
    <BrowserRouter>
      <Navbar />

      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/subscriptions" element={<Subscriptions />} />
        <Route path="/analysis" element={<Analysis />} />
        <Route path="/settings" element={<Settings />} />
        <Route path="/about" element={<About />} />
      </Routes>
    </BrowserRouter>
  );
}

export default App;