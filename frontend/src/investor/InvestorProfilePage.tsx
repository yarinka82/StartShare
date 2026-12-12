import SaveOutlinedIcon from "@mui/icons-material/SaveOutlined";
import {
  Alert,
  Box,
  Button,
  CircularProgress,
  MenuItem,
  Snackbar,
  Stack,
  TextField,
  Typography, useMediaQuery,
  useTheme
} from "@mui/material";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";
import { errorText, parseError, type ParsedError } from "../api/errors";
import type { InvestorProfileInput, Option } from "../api/types";
import { useUnsavedGuard } from "../components/UnsavedGuard";
import { useInvestor } from "./InvestorProvider";
import {FOOTER_HEIGHT} from "../components/footerConfig";

const empty: InvestorProfileInput = {
  organization_name: "",
    investor_type: "",
    country: "",
    contact_person_name: "",
    contact_email: "",
};

const toForm = (p: InvestorProfileInput | null): InvestorProfileInput =>
  p ? { ...p, investor_type: p.investor_type ?? "" } : empty;

export default function InvestorProfilePage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const theme = useTheme();
  const isMobile = useMediaQuery(theme.breakpoints.down("sm"));
  const { dicts, profile, setProfile } = useInvestor();
  const [done, setDone] = useState(false);
  const [form, setForm] = useState<InvestorProfileInput>(toForm(profile));
  const [baseline, setBaseline] = useState<InvestorProfileInput>(toForm(profile));
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<ParsedError | null>(null);
  const [saved, setSaved] = useState(false);

  const dirty = JSON.stringify(form) !== JSON.stringify(baseline);
  useUnsavedGuard(dirty && !done);
  useEffect(() => {
      if (done) navigate("/investor", { replace: true });
    }, [done, navigate]);

  const fieldError = (name: string) => err?.fields[name]?.map((c) => errorText(t, c)).join(" ");
  const set = <K extends keyof InvestorProfileInput>(key: K, value: InvestorProfileInput[K]) => {
    setForm((f) => ({ ...f, [key]: value }));
    setErr((e) => (e ? { ...e, fields: { ...e.fields, [key]: [] } } : e));
  };
  const label = (kind: "investorTypes" | "countries") => (o: Option) =>
    t(`dict.${kind}.${o.code}`, { defaultValue: o.name });

  const isNew = profile === null;
  const complete = [form.organization_name, form.country, form.contact_person_name, form.contact_email]
  .every((v) => v.trim() !== "");

  async function save() {
    setBusy(true);
    setErr(null);
    try {
      const res = await api.saveInvestorProfile({ ...form, investor_type: form.investor_type || null });
      setProfile(res);
      setBaseline(toForm(res));
      setForm(toForm(res));
      setSaved(true);
      if (isNew) setDone(true);
    } catch (ex) {
      setErr(parseError(ex));
    } finally {
      setBusy(false);
    }
  }

  return (
<Stack spacing={{ xs: 2.5, sm: 3 }} sx={{ maxWidth: 640 }}>
  <Box>
    <Typography variant="h4" component="h1" gutterBottom
      sx={{ fontWeight: 800, color: "#0b2142", fontSize: { xs: "1.5rem", sm: "2.125rem" }, lineHeight: 1.2 }}>
          {t("investor.profile.title", "Профіль інвестора")}
        </Typography>
        <Typography color="text.secondary">
          {t("investor.profile.intro", "Ці дані бачитимуть стартапи, яким ви надішлете запит на інтро")}
        </Typography>
      </Box>

      {err?.detail && <Alert severity="error">{errorText(t, err.detail)}</Alert>}

      <TextField
        required label={t("investor.profile.organization", "Організація")}
        autoComplete="organization"
        value={form.organization_name} onChange={(e) => set("organization_name", e.target.value)}
        error={!!fieldError("organization_name")} helperText={fieldError("organization_name")}
      />

      <TextField
        select
        label={t("investor.profile.typeOptional", "Тип інвестора (необов'язково)")}
        value={form.investor_type ?? ""}
        onChange={(e) => set("investor_type", e.target.value)}
        helperText={fieldError("investor_type") || t("investor.profile.typeHint", "Оберіть тип або залиште порожнім")}
        error={!!fieldError("investor_type")}
        slotProps={{ select: { displayEmpty: true, native: isMobile }, inputLabel: { shrink: true } }}
      >
        {isMobile ? (
          <>
            <option value="">{t("investor.profile.typeNone", "Не обрано")}</option>
            {dicts.investor_types.map((o) => (
              <option key={o.code} value={o.code}>{label("investorTypes")(o)}</option>
            ))}
          </>
        ) : (
          [
            <MenuItem key="" value=""><em>{t("investor.profile.typeNone", "Не обрано")}</em></MenuItem>,
            ...dicts.investor_types.map((o) => (
              <MenuItem key={o.code} value={o.code}>{label("investorTypes")(o)}</MenuItem>
            )),
          ]
        )}
      </TextField>

      <TextField
        select required label={t("investor.profile.country", "Країна")}
        value={form.country} onChange={(e) => set("country", e.target.value)}
        error={!!fieldError("country")} helperText={fieldError("country")}
        slotProps={{ select: { native: isMobile }, inputLabel: { shrink: isMobile || !!form.country } }}
      >
        {isMobile ? (
          <>
            <option value="" disabled />
            {dicts.countries.map((o) => (
              <option key={o.code} value={o.code}>{label("countries")(o)}</option>
            ))}
          </>
        ) : (
          dicts.countries.map((o) => (
            <MenuItem key={o.code} value={o.code}>{label("countries")(o)}</MenuItem>
          ))
        )}
      </TextField>

      <TextField
        required label={t("investor.profile.contactPerson", "Контактна особа")}
        autoComplete="name"
        value={form.contact_person_name} onChange={(e) => set("contact_person_name", e.target.value)}
        error={!!fieldError("contact_person_name")} helperText={fieldError("contact_person_name")}
      />
      <TextField
        required type="email" label={t("investor.profile.contactEmail", "Контактний e-mail")}
        autoComplete="email"
        slotProps={{ htmlInput: { inputMode: "email" } }}
        value={form.contact_email} onChange={(e) => set("contact_email", e.target.value)}
        error={!!fieldError("contact_email")} helperText={fieldError("contact_email")}
      />

      <Box>
        <Button
          variant="contained" size={isMobile ? "large" : "medium"} onClick={save}
          disabled={busy || !complete || (!isNew && !dirty)}
          startIcon={busy ? <CircularProgress size={18} color="inherit" /> : <SaveOutlinedIcon />}
          sx={{ textTransform: "none", fontWeight: 700, width: { xs: "100%", sm: "auto" } }}
        >
          {isNew ? t("investor.profile.saveAndContinue", "Зберегти та продовжити") : t("common.save", "Зберегти")}
        </Button>
      </Box>

    <Snackbar
      open={saved} autoHideDuration={3000} onClose={() => setSaved(false)}
      anchorOrigin={{ vertical: "bottom", horizontal: isMobile ? "center" : "right" }}
      sx={{
        bottom: { xs: "calc(8px + env(safe-area-inset-bottom))", sm: FOOTER_HEIGHT + 24 },
        left: { xs: 8, sm: "auto" }, right: { xs: 8, sm: 24 },
      }}
    >
        <Alert severity="success" variant="filled" onClose={() => setSaved(false)} sx={{ width: "100%" }}>
                {t("investor.profile.saved", "Профіль збережено")}
        </Alert>
      </Snackbar>
    </Stack>
  );
}