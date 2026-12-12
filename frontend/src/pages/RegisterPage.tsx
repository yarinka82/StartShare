import RocketLaunchOutlinedIcon from "@mui/icons-material/RocketLaunchOutlined";
import BusinessCenterOutlinedIcon from "@mui/icons-material/BusinessCenterOutlined";
import {
  Alert, Box, Button, ButtonBase, Checkbox, CircularProgress, FormControl, FormControlLabel, FormHelperText,
  Link, Stack, TextField, Typography,
} from "@mui/material";
import { useState, type FormEvent, type ReactNode } from "react";
import { Trans, useTranslation } from "react-i18next";
import { Link as RouterLink, useNavigate } from "react-router-dom";
import { useEmailVerifiedSignal } from "../hooks/useEmailVerifiedSignal";
import { api } from "../api/client";
import { errorText, parseError, type ParsedError } from "../api/errors";
import FormCard from "../components/FormCard";
import LegalDialog, { type LegalDoc } from "../components/LegalDialog";
import PasswordField from "../components/PasswordField";
import {useAuth} from "../auth/AuthContext";

/** Opens the document in a dialog; the href keeps "open in new tab" and middle-click working. */
function LegalLink({ doc, onOpen, children }: { doc: LegalDoc; onOpen: (d: LegalDoc) => void; children?: ReactNode }) {
  return (
    <Link
      href={`/legal/${doc}`}
      onClick={(e) => {
        if (e.ctrlKey || e.metaKey || e.shiftKey || e.button === 1) return; // let the browser handle it
        e.preventDefault();
        e.stopPropagation(); // do not toggle the checkbox
        onOpen(doc);
      }}
    >
      {children}
    </Link>
  );
}

function RoleCard({ selected, icon, title, desc, onClick }: {
  selected: boolean; icon: ReactNode; title: string; desc: string; onClick: () => void;
}) {
  return (
    <ButtonBase
      role="radio" aria-checked={selected} onClick={onClick} focusRipple
      sx={{
        flex: 1, minWidth: 0, display: "flex", flexDirection: "column", alignItems: "flex-start", justifyContent: "flex-start",
        textAlign: "left", gap: 0.25, p: { xs: 1.25, sm: 1.5 }, borderRadius: 3,
        border: "1px solid", borderColor: selected ? "primary.main" : "divider",
        boxShadow: selected ? (th) => `0 0 0 1px ${th.palette.primary.main}` : "none",
        bgcolor: selected ? "background.paper" : "#f1f5f9",
        transition: "border-color .15s, box-shadow .15s, background-color .15s",
        "&:hover": { bgcolor: selected ? "background.paper" : "#e9eef5" },
      }}
    >
      <Stack direction="row" spacing={1} sx={{ alignItems: "center" }}>
        <Box sx={{ color: selected ? "primary.main" : "text.secondary", display: "flex", "& svg": { fontSize: 20 } }}>{icon}</Box>
        <Typography variant="subtitle2" sx={{ fontWeight: 700, color: selected ? "text.primary" : "text.secondary" }}>
          {title}
        </Typography>
      </Stack>
      <Typography
        variant="caption" color="text.secondary"
        sx={{ display: { xs: "none", sm: "block" }, lineHeight: 1.35 }}
      >
        {desc}
      </Typography>
    </ButtonBase>
  );
}


export default function RegisterPage() {
  const { t } = useTranslation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [password2, setPassword2] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [role, setRole] = useState("startup");
  const [agb, setAgb] = useState(false);
  const [ds, setDs] = useState(false);
  const [legalDoc, setLegalDoc] = useState<LegalDoc | null>(null);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [err, setErr] = useState<ParsedError | null>(null);
  const { refresh } = useAuth();
  const navigate = useNavigate();

    // the link from the e-mail usually opens in a new tab; that tab tells this one
  useEmailVerifiedSignal(() => {
    if (!done) return;
    void refresh().then(() => navigate("/", { replace: true }));
  });

  const fieldError = (name: string) => err?.fields[name]?.map((c) => errorText(t, c)).join(" ");
  const mismatch = password2 !== "" && password !== password2;
  const canSubmit = agb && ds && !!email.trim() && !!password && password === password2 && !busy;

  const legalLabelSx = {
    alignItems: "flex-start", mx: 0,
    "& .MuiCheckbox-root": { p: 0.75, mr: 0.5 },
    "& .MuiFormControlLabel-label": { fontSize: "0.875rem", lineHeight: 1.4, pt: 0.5 },
  } as const;

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!canSubmit) return;
    setBusy(true);
    setErr(null);
    try {
      await api.register({ email: email.trim(), password, role, accept_agb: agb, accept_datenschutz: ds });
      setDone(true);
    } catch (ex) {
      setErr(parseError(ex));
    } finally {
      setBusy(false);
    }
  }

  if (done) {
    return (
      <FormCard title={t("register.doneTitle")}>
        <Alert severity="success">{t("register.doneText")}</Alert>
        <Typography variant="body2" color="text.secondary">
          {t("register.doneEmail", { email: email.trim(), defaultValue: "Лист надіслано на {{email}}. Перевірте також папку «Спам»." })}
        </Typography>
        <Typography variant="body2" color="text.secondary">
          {t("register.doneWaiting", "Після підтвердження ця сторінка перейде до входу автоматично. Якщо ви відкрили лист на іншому пристрої, просто увійдіть.")}
        </Typography>
        <Button component={RouterLink} to="/login" variant="outlined" sx={{ textTransform: "none" }}>
          {t("common.backToLogin")}
        </Button>
      </FormCard>
    );
  }

  return (
      <FormCard title={t("register.title")}>
        <Typography color="text.secondary" sx={{ mb: { xs: 1, sm: 1.5 } }}>{t("register.tagline")}</Typography>
        <form onSubmit={submit} noValidate>
          <Stack spacing={{ xs: 1.25, sm: 1.5 }}>
            {err?.detail && <Alert severity="error">{errorText(t, err.detail)}</Alert>}

        <FormControl error={!!fieldError("role")} fullWidth>
        <Stack direction="row" spacing={{ xs: 1, sm: 2 }} role="radiogroup" aria-label={t("register.iAm")}>
            <RoleCard
              selected={role === "startup"} onClick={() => setRole("startup")}
              icon={<RocketLaunchOutlinedIcon />}
              title={t("register.roleStartup")} desc={t("register.roleStartupDesc")}
            />
            <RoleCard
              selected={role === "investor"} onClick={() => setRole("investor")}
              icon={<BusinessCenterOutlinedIcon />}
              title={t("register.roleInvestor")} desc={t("register.roleInvestorDesc")}
            />
          </Stack>
          {fieldError("role") && <FormHelperText>{fieldError("role")}</FormHelperText>}
        </FormControl>

          <TextField
            size="small"
            label={t("common.email")} name="email" type="email" autoComplete="email" required
            value={email} onChange={(e) => setEmail(e.target.value)}
            error={!!fieldError("email")} helperText={fieldError("email")}
            slotProps={{ htmlInput: { inputMode: "email", enterKeyHint: "next", autoCapitalize: "none", autoCorrect: "off", spellCheck: false } }}
          />
          <PasswordField
            size="small"
            label={t("common.password")} name="password" autoComplete="new-password" required
            visible={showPw} onVisibleChange={setShowPw}
            value={password} onChange={(e) => setPassword(e.target.value)}
            error={!!fieldError("password")} helperText={fieldError("password") ?? t("register.passwordHelper")}
          />
          <PasswordField
            size="small"
            label={t("register.confirmPassword")} name="password2" autoComplete="new-password" required
            visible={showPw} onVisibleChange={setShowPw}
            value={password2} onChange={(e) => setPassword2(e.target.value)}
            error={mismatch} helperText={mismatch ? t("register.passwordMismatch") : undefined}
          />

        <Stack spacing={0}>
          <FormControl error={!!fieldError("accept_agb")}>
            <FormControlLabel
              sx={legalLabelSx}
              control={<Checkbox checked={agb} onChange={(e) => setAgb(e.target.checked)} />}
              label={<Trans i18nKey="register.agb" components={{ link: <LegalLink doc="agb" onOpen={setLegalDoc} /> }} />}
            />
            {fieldError("accept_agb") && <FormHelperText>{fieldError("accept_agb")}</FormHelperText>}
          </FormControl>
          <FormControl error={!!fieldError("accept_datenschutz")}>
            <FormControlLabel
               sx={legalLabelSx}
              control={<Checkbox checked={ds} onChange={(e) => setDs(e.target.checked)} />}
              label={<Trans i18nKey="register.datenschutz" components={{ link: <LegalLink doc="datenschutz" onOpen={setLegalDoc} /> }} />}
            />
            {fieldError("accept_datenschutz") && <FormHelperText>{fieldError("accept_datenschutz")}</FormHelperText>}
          </FormControl>
        </Stack>

          <Button
            type="submit" variant="contained" size="large" disabled={!canSubmit}
            startIcon={busy ? <CircularProgress size={18} color="inherit" /> : undefined}
          >
            {t("register.submit")}
          </Button>
          <Button component={RouterLink} to="/login" sx={{ textTransform: "none" }}>
            {t("register.haveAccount")}
          </Button>
          <Typography variant="caption" color="text.secondary" align="center">
            {t("register.perks")}
          </Typography>


        </Stack>
      </form>
      <LegalDialog doc={legalDoc} onClose={() => setLegalDoc(null)} />
    </FormCard>
  );
}