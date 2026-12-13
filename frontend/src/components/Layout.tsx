import AdminPanelSettingsIcon from "@mui/icons-material/AdminPanelSettings";
import LogoutIcon from "@mui/icons-material/Logout";
import MenuIcon from "@mui/icons-material/Menu";
import {
  AppBar, Box, Button, Container, Divider, Drawer, IconButton, List,
  ListItemButton, ListItemIcon, ListItemText, Toolbar, Typography, useMediaQuery, useTheme
} from "@mui/material";
import { useTranslation } from "react-i18next";
import { Link as RouterLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import AppFooter from "./AppFooter";
import AuthBackground from "./AuthBackground";
import { FOOTER_HEIGHT } from "./footerConfig";
import LanguageSwitcher from "./LanguageSwitcher";
import { UnsavedGuardProvider, useGuardedLink, useRequestLeave } from "./UnsavedGuard";
import {useState} from "react";

function LayoutShell() {
  const { t } = useTranslation();
  const { user, loading, logout } = useAuth();
  const signedOut = !loading && !user;
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const guardLink = useGuardedLink();
  const requestLeave = useRequestLeave();
  const theme = useTheme();
  const isMobile = useMediaQuery(theme.breakpoints.down("md"));
  const [drawerOpen, setDrawerOpen] = useState(false);
  const staffArea = pathname.startsWith("/staff");
  const wide = staffArea || pathname.startsWith("/profile") || pathname.startsWith("/investor");
  const maxWidth = staffArea ? "xl" : wide ? "lg" : "md";

  type NavItem = { to: string; label: string };
  const navItems: NavItem[] =
    user?.role === "investor"
      ? [
          { to: "/investor/profile", label: t("investor.profile.title", "Профіль інвестора") },
          { to: "/investor", label: t("nav.mandate", "Мандат") },
          { to: "/investor/feed", label: t("nav.feed", "Дайджест") },
        ]
      : user?.role === "startup"
        ? [{ to: "/profile", label: t("nav.profile", "Мій профіль") }]
        : [];
  if (user?.role === "staff") navItems.push({ to: "/staff/dashboard", label: t("nav.staffPanel", "Адмін-панель") });

  const handleLogout = () =>
    requestLeave(async () => {
      await logout();
      navigate("/login");
    });

return (
  <Box
    sx={{
      minHeight: "100dvh",
      width: "100%",
      overflowX: "clip",
      pb: { xs: 0, sm: `${FOOTER_HEIGHT}px` },
      bgcolor: wide ? "grey.100" : "background.default",
      position: "relative", display: "flex", flexDirection: "column",
    }}
  >
    {signedOut && <AuthBackground />}

    <AppBar
      position="relative" elevation={0}
      sx={{
        zIndex: 1,
        pt: "env(safe-area-inset-top)",
        ...(signedOut && { bgcolor: "transparent" }),
      }}
    >
      <Toolbar sx={{ gap: { xs: 0.5, md: 2 }, px: { xs: 1, sm: 3 }, minWidth: 0 }}>
        {isMobile && user && (
          <IconButton color="inherit" edge="start" aria-label={t("nav.menu", "Меню")} onClick={() => setDrawerOpen(true)}>
            <MenuIcon />
          </IconButton>
        )}

        <Typography
          variant="h6" noWrap component={RouterLink} to="/" onClick={guardLink("/")}
          sx={{
            color: "inherit", textDecoration: "none", fontWeight: 800, letterSpacing: -0.5,
            fontSize: { xs: "1.05rem", sm: "1.25rem" }, minWidth: 0, flexShrink: 1,
          }}
        >
          {t("app.name")}
        </Typography>

        {/* десктопная навигация */}
        <Box sx={{ flexGrow: 1, display: { xs: "none", md: "flex" }, gap: 1, ml: 2 }}>
          {navItems.map((n) => (
            <Button
              key={n.to} component={RouterLink} to={n.to} onClick={guardLink(n.to)}
              color={n.to === "/staff/dashboard" ? "error" : "inherit"}
              startIcon={n.to === "/staff/dashboard" ? <AdminPanelSettingsIcon /> : undefined}
              sx={n.to === "/staff/dashboard" ? { fontWeight: 700 } : undefined}
            >
              {n.label}
            </Button>
          ))}
        </Box>
        <Box sx={{ flexGrow: 1, display: { xs: "block", md: "none" } }} />

        <LanguageSwitcher />

        {user && (
          isMobile ? (
            <IconButton color="inherit" edge="end" aria-label={t("nav.logout")} onClick={handleLogout}>
              <LogoutIcon />
            </IconButton>
          ) : (
            <Button color="inherit" startIcon={<LogoutIcon />} onClick={handleLogout}>{t("nav.logout")}</Button>
          )
        )}
      </Toolbar>
    </AppBar>

    <Drawer anchor="left" open={drawerOpen} onClose={() => setDrawerOpen(false)}
      slotProps={{ paper: { sx: { width: 280, maxWidth: "85vw" } } }}>
      <Box sx={{ pt: "env(safe-area-inset-top)" }}>
        <Typography variant="h6" sx={{ px: 2, py: 2, fontWeight: 800 }}>{t("app.name")}</Typography>
        <Divider />
        <List>
          {navItems.map((n) => {
            const selected = pathname === n.to;
            return (
              <ListItemButton
                key={n.to} selected={selected} component={RouterLink} to={n.to}
                onClick={(e) => { guardLink(n.to)(e); setDrawerOpen(false); }}
                sx={{ minHeight: 48 }}
              >
                {n.to === "/staff/dashboard" && <ListItemIcon sx={{ minWidth: 40 }}><AdminPanelSettingsIcon color="error" /></ListItemIcon>}
                <ListItemText primary={n.label} />
              </ListItemButton>
            );
          })}
        </List>
        {user && (
          <>
            <Divider />
            <List>
              <ListItemButton sx={{ minHeight: 48 }} onClick={() => { setDrawerOpen(false); handleLogout(); }}>
                <ListItemIcon sx={{ minWidth: 40 }}><LogoutIcon /></ListItemIcon>
                <ListItemText primary={t("nav.logout")} />
              </ListItemButton>
            </List>
          </>
        )}
      </Box>
    </Drawer>


          <Container maxWidth={maxWidth} sx={{ py: { xs: 3, md: 5 }, position: "relative", zIndex: 1, flexGrow: 1 }}>
            <Outlet />
          </Container>

          {/* Mandatory legal footer */}
          <AppFooter variant={signedOut ? "auth" : "app"} />
        </Box>
      );
    }

export default function Layout() {
  return (
    <UnsavedGuardProvider>
      <LayoutShell />
    </UnsavedGuardProvider>
  );
}