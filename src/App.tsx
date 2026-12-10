import Navbar from "./components/Navbar";
import Hero from "./components/Hero";
import Marketplace from "./components/Marketplace";
import InstantCost from "./components/InstantCost";
import Management from "./components/Management";
import HowItWorks from "./components/HowItWorks";
import Suppliers from "./components/Suppliers";
import FAQ from "./components/FAQ";
import ContactCTA from "./components/ContactCTA";
import Footer from "./components/Footer";
import ManufacturerDashboard from "./components/ManufacturerDashboard";
import DistributorDashboard from "./components/DistributorDashboard";
import AdminDashboard from "./components/AdminDashboard";
import BusinessDashboard from "./components/BusinessDashboard";
import CafeWorkspace from "./components/CafeWorkspace";
import CafePortal from "./components/CafePortal";
import InvitationLanding from "./components/InvitationLanding";
import ProductDetail from "./components/ProductDetail";
import WholesaleMarketplace from "./components/WholesaleMarketplace";
import SellerStore from "./components/SellerStore";
import CoffeeMarket from "./components/CoffeeMarket";
import RoasteryDashboard from "./components/RoasteryDashboard";
import RecipeStudio from "./components/RecipeStudio";
import RoasteryAuthPage from "./components/RoasteryAuth";
import OtpVerificationPage from "./components/OtpVerificationPage";
import { AccountPage, ContactPage, InfoPage, NotFoundPage } from "./components/SitePages";

export default function App() {
  const path = window.location.pathname.replace(/\/+$/, "") || "/";

  if (path === "/coffeeMarket" || path.startsWith("/coffeeMarket/")) return <CoffeeMarket />;
  if (path === "/verify-otp") return <OtpVerificationPage />;
  if (path === "/roastery/login") return <RoasteryAuthPage />;
  if (path === "/roastery" || path.startsWith("/roastery/")) return <RoasteryDashboard />;
  if (path === "/admin" || path.startsWith("/admin/")) return <AdminDashboard />;
  if (path === "/cafe/recipes") return <RecipeStudio />;
  if (path === "/cafe" || path.startsWith("/cafe/")) return <><CafeWorkspace /><a href="/cafe/recipes" aria-label="رفتن به استودیو رسپی" style={{position:"fixed",left:22,bottom:22,zIndex:80,display:"inline-flex",alignItems:"center",gap:9,padding:"12px 16px",borderRadius:14,background:"#416b50",color:"#fff",textDecoration:"none",fontSize:12,fontWeight:800,boxShadow:"0 8px 26px rgba(30,60,38,.22)"}}>استودیو کاتالوگ و رسپی</a></>;
  if (path.startsWith("/invite/")) return <InvitationLanding />;
  if (path.startsWith("/business/")) return <BusinessDashboard />;
  if (path === "/manufacturer" || path.startsWith("/manufacturer/")) return <ManufacturerDashboard />;
  if (path === "/distributor" || path.startsWith("/distributor/")) return <DistributorDashboard />;
  if (path.startsWith("/products/")) return <ProductDetail />;
  if (path.startsWith("/sellers/")) return <SellerStore />;
  const pathSegments = path.split("/").filter(Boolean);
  const reservedCafeRouteRoots = ["admin","cafe","invite","business","manufacturer","distributor","products","sellers","marketplace","coffeeMarket","roastery","verify-otp","cart","checkout","orders","login","register","contact","about","privacy","terms","support"];
  if (pathSegments.length === 2 && !reservedCafeRouteRoots.includes(pathSegments[0])) return <CafePortal />;
  if (["/marketplace", "/cart", "/checkout", "/orders"].includes(path) || path.startsWith("/orders/")) return <WholesaleMarketplace />;
  if (path === "/login") return <AccountPage mode="login" />;
  if (path === "/register") return <AccountPage mode="register" />;
  if (path === "/contact") return <ContactPage />;
  if (path === "/about") return <InfoPage page="about" />;
  if (path === "/privacy") return <InfoPage page="privacy" />;
  if (path === "/terms") return <InfoPage page="terms" />;
  if (path === "/support") return <InfoPage page="support" />;
  if (path !== "/") return <NotFoundPage />;

  return <>
    <Navbar />
    <main>
      <Hero />
      <Marketplace />
      <InstantCost />
      <Management />
      <HowItWorks />
      <Suppliers />
      <FAQ />
      <ContactCTA />
    </main>
    <Footer />
  </>;
}
